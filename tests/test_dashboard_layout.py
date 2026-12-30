"""Full-screen dashboard: both intake modes at desktop resolutions without page scrolling, a usable single
column on phones, mode switching that keeps entered data, and the history panel's search, filters,
pagination, actions, regeneration and progress.

The page and its scripts are the real dashboard served by the real handler; only the history list is a
fictional fixture (request interception), so every layout case has the same rows. End-to-end flows
(builder, real downloads, session renewal) are covered by dashboard/check_automation.py."""
import re
import json
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
sys.path.insert(0, str(ROOT / 'tests'))
from test_extraction_recovery import browser_or_skip  # noqa: E402

ROLES = ['React.js Developer', 'Angular Developer', 'Java Backend Developer', 'Python Backend Developer', 'Node.js Developer']
CATEGORIES = [('Job role relevance', 15), ('Supported keyword coverage', 20), ('Skills alignment', 15),
              ('Professional experience', 15), ('Project relevance', 10), ('Resume structure', 10),
              ('Content quality', 10), ('Evidence completeness', 5)]


def fake_jobs(count=15):
    """Fictional history: one waiting for input, one running, one stopped, the rest complete."""
    now = time.time()
    jobs = []
    for i in range(count):
        job = {'id': f'{i:02d}' + 'f' * 62, 'candidate': f'Candidate {i:02d} Example', 'role': ROLES[i % len(ROLES)],
               'created': now - i * 3600, 'updated': now - i * 3600, 'notice': [], 'attempts': 0, 'next_retry': 0,
               'error': None, 'regenerable': False, 'status': 'complete', 'stage': 'Verified resume ready', 'percent': 100}
        if i == 0:
            job.update(status='needs_input', stage='Confirming essential career facts', percent=30,
                       error='A client-ready resume needs real work and technology evidence.',
                       questions=[{'id': 'experience.0.bullets', 'field': 'bullets', 'label': 'Actual work at Example Works',
                                   'explanation': 'In your own simple words, what did you do?', 'value': ''}], proposals=[])
        elif i == 1:
            job.update(status='processing', stage='Compiling LaTeX with pdfLaTeX', percent=72)
        elif i == 2:
            job.update(status='blocked', stage='Needs operator attention', percent=0,
                       error='The resume did not pass the final fact check, so nothing was published.')
        else:
            job.update(revision=f'candidate-{i:02d}/abc{i:02d}', overleaf=f'https://www.overleaf.com/project/abc{i:02d}',
                       regenerable=True,
                       ats={'ats_readiness': 60 + i, 'categories': [{'label': n, 'points': m - 1, 'max': m} for n, m in CATEGORIES],
                            'recommendations': ['Add a project that uses the role\'s core tools.'],
                            'role_relevant_skills': ['TypeScript'], 'suggested_skills': ['GraphQL']})
        jobs.append(job)
    return jobs


class DashboardLayoutTests(unittest.TestCase):
    def test_all_pages_fit_phone_and_desktop_widths(self):
        for width in (390, 1440):
            page = self.browser.new_page(viewport={'width': width, 'height': 900})
            try:
                # The classic addresses (/workflow, /ai-builder, /operations) redirect to / (test_one_dashboard).
                for route in ('/', '/candidates', '/roles', '/apply', '/apply/status'):
                    with self.subTest(width=width, route=route):
                        response = page.goto(self.origin + route)
                        self.assertEqual(response.status, 200)
                        if route == '/roles':
                            page.locator('#roles-list li').first.wait_for()
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
            finally:
                page.close()

    def test_the_candidates_header_fits_a_phone_in_a_wide_font(self):
        # Its header (brand, My Resumes, History, Candidates) fit Windows' Segoe UI but not the Linux CI's wider
        # fallback font at 390px (December 2026). A wide font on every platform: Verdana, else DejaVu Sans.
        for width in (320, 390):
            page = self.browser.new_page(viewport={'width': width, 'height': 900}, bypass_csp=True)
            try:
                page.goto(self.origin + '/candidates')
                page.add_style_tag(content='* { font-family: Verdana, "DejaVu Sans", sans-serif !important; }')
                with self.subTest(width=width):
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
            finally:
                page.close()

    @classmethod
    def setUpClass(cls):
        from resume_bot.pipeline import CODE
        from resume_bot.storage import write_json
        from resume_dashboard import Workspace, handler
        cls.temp = tempfile.TemporaryDirectory()
        workspace = Workspace(Path(cls.temp.name), code_root=ROOT)
        write_json(workspace.inbox / '.resume-bot-health.json', {'last_scan': time.time(), 'code': CODE})
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(workspace, '', 't'))
        cls.origin = f'http://127.0.0.1:{cls.server.server_port}'
        cls.server.RequestHandlerClass = handler(workspace, cls.origin, 't')
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.temp.cleanup()

    def setUp(self):
        self.playwright, self.browser = browser_or_skip(self)
        self.addCleanup(self.playwright.stop)
        self.addCleanup(self.browser.close)
        self.posts = []
        self.delete_failures = []

    def open(self, jobs=None, **context):
        page = self.browser.new_page(**context)
        jobs = jobs if jobs is not None else fake_jobs()

        def answer(route):
            self.posts.append(json.loads(route.request.post_data))
            route.fulfill(status=200, content_type='application/json', body=json.dumps({'id': 'a' * 64, 'status': 'queued'}))
        page.route('**/api/automation/answer', answer)

        def history(route):
            if route.request.method == 'GET':
                route.fulfill(status=200, content_type='application/json', body=json.dumps({'jobs': jobs}))
            else:
                route.continue_()

        def regenerate(route):
            self.posts.append(json.loads(route.request.post_data))
            route.fulfill(status=202, content_type='application/json', body=json.dumps({'id': 'r' * 64}))

        def delete(route):
            # Behaves like the server: deletes what it was asked to, keeps a resume being prepared.
            body = json.loads(route.request.post_data)
            self.posts.append(body)
            if self.delete_failures:
                error = self.delete_failures.pop(0)
                return route.fulfill(status=503, content_type='application/json', body=json.dumps({'error': error}))
            chosen = [j for j in jobs if body.get('all') or j['id'] == body.get('id')]
            kept = [{'id': j['id'], 'reason': 'in_progress'} for j in chosen if j['status'] == 'processing']
            removed = [j for j in chosen if j['status'] != 'processing']
            for job in removed:
                jobs.remove(job)
            route.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'deleted': len(removed), 'kept': kept}))
        page.route('**/api/automation', history)
        page.route('**/api/automation/regenerate', regenerate)
        page.route('**/api/automation/delete', delete)
        page.goto(self.origin)
        page.locator('#auto-job-list > li').first.wait_for()
        page.locator('#auto-role-options option').first.wait_for(state='attached')
        return page

    def measure(self, page):
        return page.evaluate('''() => {
            const de = document.documentElement, box = s => document.querySelector(s).getBoundingClientRect();
            return {pageY: de.scrollHeight - innerHeight, pageX: de.scrollWidth - innerWidth, width: innerWidth,
                    dash: box('.auto-dash').width, create: box('.auto-create').width, history: box('#auto-jobs').width,
                    createTop: box('.auto-create').top, createBottom: box('.auto-create').bottom, historyTop: box('#auto-jobs').top,
                    createScroll: document.querySelector('.auto-create').scrollHeight - document.querySelector('.auto-create').clientHeight,
                    body: parseFloat(getComputedStyle(document.body).fontSize),
                    label: parseFloat(getComputedStyle(document.querySelector('#ai-form label')).fontSize),
                    submit: box('#auto-submit').height};
        }''')

    def test_desktop_uses_the_full_screen_without_page_scrolling_in_both_modes(self):
        for width, height in ((1366, 768), (1440, 900), (1920, 1080)):
            page = self.open(viewport={'width': width, 'height': height})
            for mode in ('Enter Manually', 'Upload Files'):
                with self.subTest(resolution=f'{width}x{height}', mode=mode):
                    page.get_by_label(mode).check()
                    m = self.measure(page)
                    self.assertLessEqual(m['pageY'], 0, 'no page-level vertical scrolling')
                    self.assertLessEqual(m['pageX'], 0, 'no horizontal scrolling')
                    self.assertGreaterEqual(m['dash'], 0.95 * m['width'], 'the dashboard spans the screen')
                    self.assertAlmostEqual(m['create'] / (m['create'] + m['history']), 0.35, delta=0.02)
                    self.assertGreaterEqual(m['body'], 14, 'readable text, no scaling tricks')
                    self.assertGreaterEqual(m['label'], 13)
                    self.assertGreaterEqual(m['submit'], 40)
                    if mode.startswith('Enter Manually'):
                        self.assertLessEqual(m['createScroll'], 0, 'the whole form fits, Create verified resume included')
                    rows = page.locator('#auto-job-list > li').count()
                    self.assertTrue(3 <= rows <= 12, 'one bounded page of history, sized to the panel')
                    self.assertEqual(page.locator('#auto-page').inner_text(), f'Showing 1 – {rows} of 15 resumes')
                    self.assertTrue(page.locator('#auto-pager').is_visible(), 'page numbers when there is more than one page')
            with self.subTest(resolution=f'{width}x{height}', state='expanded details'):
                page.get_by_label('Enter Manually').check()
                page.get_by_text('More details', exact=True).click()
                self.assertLessEqual(self.measure(page)['pageY'], 0, 'expanded details scroll inside the form panel')
            page.close()

    def test_phone_layout_is_one_column_without_sideways_scrolling(self):
        for device in ('iPhone 13', 'Galaxy S9+'):
            with self.subTest(device=device):
                page = self.open(**self.playwright.devices[device])
                m = self.measure(page)
                self.assertLessEqual(m['pageX'], 0)
                self.assertGreaterEqual(m['historyTop'], m['createBottom'] - 1, 'My resumes follows the form')
                self.assertGreaterEqual(m['submit'], 44, 'touch-friendly')
                page.get_by_label('Enter Manually').check()
                name, phone = page.get_by_label('Full name').bounding_box(), page.get_by_label('Phone', exact=True).bounding_box()
                self.assertGreaterEqual(phone['y'], name['y'] + name['height'], 'Full name and Phone stack on a phone')
                self.assertGreaterEqual(phone['width'], 250, 'room for the whole "Enter phone number" placeholder')
                page.get_by_label('Upload Files').check()
                self.assertLessEqual(self.measure(page)['pageX'], 0)
                # Every control of a complete card stays inside the card: nothing overlaps or spills sideways.
                row = page.locator('#auto-job-list > li[data-status="complete"]').first
                outside = row.evaluate('''li => { const card = li.getBoundingClientRect();
                    return [...li.querySelectorAll('.auto-main > *, .auto-actions > :is(a, button)')].filter(el => {
                        const box = el.getBoundingClientRect();
                        return box.left < card.left - 0.5 || box.right > card.right + 0.5; }).length; }''')
                self.assertEqual(outside, 0)
                for name in ('Download PDF', 'Preview PDF', 'Details'):
                    self.assertTrue(row.get_by_role('link' if name != 'Details' else 'button', name=name, exact=True).is_visible())
                row.get_by_role('button', name='More actions for Candidate 03 Example').click()
                menu = row.locator('.auto-menu')
                self.assertTrue(menu.is_visible())
                box, width = menu.bounding_box(), page.evaluate('innerWidth')
                self.assertTrue(box['x'] >= 0 and box['x'] + box['width'] <= width, 'the menu stays on screen')
                self.assertLessEqual(self.measure(page)['pageX'], 0)
                # Scrolling the page a little keeps the menu open and attached to its button.
                page.mouse.wheel(0, 60)
                page.wait_for_timeout(250)
                kebab = row.locator('.auto-kebab').bounding_box()
                box = menu.bounding_box()
                self.assertTrue(menu.is_visible())
                self.assertAlmostEqual(box['x'] + box['width'], kebab['x'] + kebab['width'], delta=1.5)
                self.assertTrue(abs(box['y'] - (kebab['y'] + kebab['height'])) < 12 or box['y'] + box['height'] < kebab['y'] + 1)
                page.close()

    def test_resume_cards_keep_the_identity_and_actions_visible_at_wrap_widths(self):
        from playwright.sync_api import expect

        jobs = [job for job in fake_jobs(4) if job['status'] != 'blocked']
        for job in jobs:
            job.update(candidate='Samantha Elizabeth Robertson-Washington',
                       role='Senior Enterprise Application and Platform Engineering Specialist')
            submitted = {'key': 'submission', 'status': 'completed', 'started': job['created'],
                         'ended': job['created'] + 1, 'seconds': 1, 'ai_requests': 0}
            status = job['status']
            current = {'key': 'confirmation' if status == 'needs_input' else 'draft',
                       'status': 'awaiting_confirmation' if status == 'needs_input' else 'processing',
                       'started': job['created'] + 1, 'ai_requests': 0}
            if status == 'complete':
                job['ats']['standards'] = {'applicable': 6, 'met': 5, 'verified': False}
                current.update(key='delivery', status='completed', ended=job['created'] + 2, seconds=1)
            job['execution'] = [submitted, current]

        page = self.open(jobs=jobs, viewport={'width': 1366, 'height': 768})
        try:
            # These widths include the CSS viewports reached by browser zoom changes on desktop.
            for width, height in ((1366, 768), (1518, 854), (1920, 1080), (2560, 1440), (768, 1024), (390, 844)):
                with self.subTest(width=width):
                    page.set_viewport_size({'width': width, 'height': height})
                    cards = page.locator('#auto-job-list > li')
                    expect(cards).to_have_count(3)
                    self.assertEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
                    for card in cards.all():
                        status = card.get_attribute('data-status')
                        geometry = card.evaluate('''card => {
                            const rect = node => node.getBoundingClientRect();
                            const outer = rect(card), head = rect(card.querySelector('.auto-main'));
                            const meta = card.querySelector('.auto-meta');
                            const identity = rect(meta);
                            const targets = [...card.querySelectorAll('.auto-main a, .auto-main button')]
                                .filter(control => rect(control).width > 0);
                            const clipped = [...meta.querySelectorAll('.auto-name,.auto-role,time')].some(node => {
                                const range = document.createRange();
                                range.selectNodeContents(node);
                                const bounds = rect(node);
                                return Array.from(range.getClientRects()).some(line =>
                                    line.left < bounds.left - 1 || line.right > bounds.right + 1);
                            });
                            return {clipped, metadataWidth: identity.width,
                                    actionsOutside: targets.some(control =>
                                        rect(control).left < outer.left - 1 || rect(control).right > outer.right + 1),
                                    actionsBelow: targets.every(control => rect(control).top >= identity.bottom - 1),
                                    timelineGap: rect(card.querySelector('.auto-execution')).top - head.bottom,
                                    hasCardScroll: card.scrollWidth > card.clientWidth + 1};
                        }''')
                        self.assertFalse(geometry['clipped'], (status, geometry))
                        self.assertFalse(geometry['actionsOutside'], (status, geometry))
                        self.assertFalse(geometry['hasCardScroll'], (status, geometry))
                        self.assertGreaterEqual(geometry['metadataWidth'], 150)
                        self.assertLessEqual(geometry['timelineGap'], 68)
                        if status == 'complete':
                            self.assertLessEqual(geometry['timelineGap'], 16)
                            if width in (1366, 768, 390):
                                self.assertTrue(geometry['actionsBelow'], (width, geometry))
                            expect(card.get_by_text('ATS 63', exact=True)).to_be_visible()
                        expect(card.locator('.auto-milestones > li')).to_have_count(6)
                        expect(card.locator('.auto-execution-advanced')).not_to_have_attribute('open', '')
        finally:
            page.close()

    def test_live_gpu_reading_and_inference_are_distinct_and_survive_refresh(self):
        from playwright.sync_api import expect

        job = fake_jobs(2)[1]
        now = time.time()
        model = {'requests': 1, 'placement': {'model': 'fixture-model', 'gpu_percent': 71, 'sampled_at': now},
                 'gpu_samples': [{'index': 0, 'utilization': 87, 'memory_mib': 5512, 'capacity_mib': 8188}],
                 'gpu_sampled_at': now}
        request = {'model': 'fixture-model', 'started': now - 3, 'checked': now,
                   'state': 'gpu', 'device_available': True}
        draft = {'key': 'draft', 'status': 'processing', 'started': now - 3, 'ai_requests': 1,
                 'last_model': 'fixture-model', 'ai_request': request, 'models': {'fixture-model': model}}
        job.update(stage='AI resume generation', execution=[draft])
        page = self.open(jobs=[job], viewport={'width': 390, 'height': 844})
        try:
            flow = page.locator('.auto-execution')
            flow.locator(':scope > summary').click()
            strip = flow.locator('.auto-flow-strip')
            details = flow.locator('.auto-execution-advanced')
            expect(strip.locator('dt')).to_have_text(['Current stage', 'Progress', 'Elapsed', 'AI request'])
            expect(strip).not_to_contain_text(re.compile('offload|inference|GPU|VRAM|Ollama|utilization', re.I))
            expect(flow.locator('.auto-flow-next')).to_have_count(0)
            expect(details).not_to_have_attribute('open', '')
            details.locator('summary').first.click()
            expect(details).to_contain_text('GPU processing')
            expect(details).to_contain_text('71% of model in VRAM')
            expect(details).to_contain_text('87% utilization')
            expect(details).to_contain_text('5512/8188 MiB VRAM')
            expect(details).to_contain_text('Measured inference · Pending final Ollama counters')
            clock = strip.locator('span[data-since]')
            expect(clock).to_have_text(re.compile(r'^00:0[3-9]$'))
            first = clock.inner_text()
            expect(clock).not_to_have_text(first)
            for state, label in (('loading', 'Model loading'), ('unavailable', 'Telemetry unavailable'),
                                 ('cpu', 'CPU processing')):
                request.update(state=state, checked=time.time(), device_available=False)
                if state == 'cpu':
                    model['placement'].update(gpu_percent=0, sampled_at=time.time())
                expect(details).to_contain_text(label)
                expect(details).to_contain_text('Last reading:')
                expect(details).to_contain_text('IST')
            draft.pop('ai_request')
            draft.update(status='completed', ended=time.time())
            model['inference_seconds'] = 2.42
            expect(strip).to_contain_text('Idle')
            expect(details).to_contain_text('Measured inference · 2.4 s')
            expect(details).to_contain_text('Last offload: 0%')
            expect(clock).to_have_count(0)
            self.assertEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        finally:
            page.close()

    def test_three_dot_menu_holds_the_other_actions_and_opens_and_closes(self):
        from playwright.sync_api import expect
        page = self.open(viewport={'width': 1440, 'height': 900})
        page.get_by_label('Filter by status').select_option('complete')
        row = page.locator('#auto-job-list > li[data-status="complete"]').first
        kebab = row.get_by_role('button', name='More actions for Candidate 03 Example')
        menu = row.locator('.auto-menu')
        self.assertTrue(menu.is_hidden(), 'closed until asked for')
        for name in ('Download LaTeX', 'Download Overleaf PDF', 'Open Overleaf project'):
            self.assertEqual(row.get_by_role('link', name=name, exact=True).count(), 0, f'{name} is in the menu')
        kebab.click()
        self.assertTrue(menu.is_visible())
        self.assertEqual(kebab.get_attribute('aria-expanded'), 'true')
        self.assertEqual(menu.locator('a, button').evaluate_all('items => items.map(i => i.textContent.trim())'),
                         ['LaTeX', 'Overleaf PDF', 'Open Overleaf', 'Regenerate', 'Delete'])
        k, m = kebab.bounding_box(), menu.bounding_box()
        self.assertAlmostEqual(m['x'] + m['width'], k['x'] + k['width'], delta=1.5, msg='right-aligned with its button')
        self.assertGreater(m['y'], k['y'] + k['height'] - 1, 'opens below its button')
        expect(menu.locator('a').first).to_be_focused()  # focus moves into the menu
        page.keyboard.press('ArrowDown')
        self.assertEqual(page.evaluate('document.activeElement.textContent.trim()'), 'Overleaf PDF')
        page.keyboard.press('Escape')
        self.assertTrue(menu.is_hidden(), 'Escape closes it')
        self.assertEqual(kebab.get_attribute('aria-expanded'), 'false')
        kebab.click()
        page.mouse.click(5, 300)
        self.assertTrue(menu.is_hidden(), 'a click elsewhere closes it')
        kebab.click()
        kebab.click()
        self.assertTrue(menu.is_hidden(), 'the button toggles it')
        # Only one menu is open at a time.
        page.locator('#auto-job-list > li .auto-kebab').nth(1).click()
        kebab.click()
        expect(page.locator('.auto-menu:popover-open')).to_have_count(1)
        self.assertTrue(menu.is_visible())
        page.keyboard.press('Escape')
        # A card near the bottom of a short window opens its menu upward, fully on screen.
        page.set_viewport_size({'width': 1366, 'height': 768})
        last = page.locator('#auto-job-list > li .auto-kebab').last
        last.click()
        opened = page.locator('.auto-menu:popover-open')
        expect(opened).to_have_count(1)
        o, k = opened.bounding_box(), last.bounding_box()
        self.assertTrue(o['y'] >= 0 and o['y'] + o['height'] <= 768, 'on screen')
        if k['y'] + k['height'] + o['height'] + 6 > 768:
            self.assertLess(o['y'] + o['height'], k['y'] + 1, 'opens upward when there is no room below')
        page.close()

    def test_pagination_is_hidden_when_everything_fits_on_one_page(self):
        page = self.open(jobs=fake_jobs(4), viewport={'width': 1920, 'height': 1080})
        self.assertEqual(page.locator('#auto-page').inner_text(), 'Showing 1 – 4 of 4 resumes')
        self.assertTrue(page.locator('#auto-pager').is_hidden())
        self.assertEqual(page.locator('#auto-count').inner_text(), '4')
        self.assertEqual(page.locator('#auto-done').inner_text(), '1')
        stats = page.locator('#auto-stats').inner_text()
        for label in ('Total Resumes', 'Completed', 'In Progress'):
            self.assertIn(label, stats)
        self.assertEqual(page.locator('#auto-done-percent').count(), 0, 'no summary progress bar')
        page.close()

    def test_switching_modes_keeps_what_was_entered(self):
        page = self.open(viewport={'width': 1366, 'height': 768})
        self.assertTrue(page.get_by_label('Upload Files').is_checked(), 'upload is the default')
        self.assertLess(page.locator('#auto-upload').bounding_box()['y'], page.locator('#auto-role').bounding_box()['y'],
                        'documents come before the target role')
        # Upload Files: only the files, Target Role, consent and Create Resume.
        self.assertFalse(page.locator('#auto-manual').is_visible(), 'no typed fields with Upload Files')
        for text in ('Full name', 'Phone', 'More details'):
            self.assertFalse(page.get_by_text(text, exact=True).is_visible(), text)
        self.assertTrue(page.get_by_text('Choose Files').is_visible())
        self.assertTrue(page.locator('#auto-consent').is_visible())
        page.get_by_label('Target Role').fill('React.js Developer')
        page.get_by_label('Enter Manually').check()
        self.assertTrue(page.get_by_placeholder('Enter full name').is_visible())
        self.assertTrue(page.get_by_placeholder('Enter phone number').is_visible())
        page.get_by_label('Full name').fill('Kiran Example (fictional)')
        page.get_by_label('Phone', exact=True).fill('+91 90000 00000')
        page.locator('#auto-background').fill('Worked at Example Works as Frontend Developer from 2023.')
        page.get_by_label('Upload Files').check()
        self.assertFalse(page.locator('#auto-manual').is_visible(), 'typed fields hide again with Upload Files')
        with tempfile.TemporaryDirectory() as folder:
            resume = Path(folder) / 'resume.txt'
            resume.write_text('Kiran Example (fictional)\n+91 90000 00000\n', encoding='utf-8')
            page.locator('#auto-file').set_input_files(str(resume))
        page.get_by_label('Enter Manually').check()
        self.assertEqual(page.get_by_label('Full name').input_value(), 'Kiran Example (fictional)')
        self.assertEqual(page.get_by_label('Phone', exact=True).input_value(), '+91 90000 00000')
        self.assertIn('Example Works', page.locator('#auto-background').input_value())
        page.get_by_label('Upload Files').check()
        self.assertEqual(page.evaluate("document.querySelector('#auto-file').files.length"), 1, 'the chosen file stays')
        self.assertEqual(page.get_by_label('Target role').input_value(), 'React.js Developer')
        page.close()

    def test_multiple_evidence_documents_are_sent_in_one_submission(self):
        page = self.open(viewport={'width': 1366, 'height': 768})

        def submit(route):
            if route.request.method == 'POST':
                route.fulfill(status=202, content_type='application/json',
                              body=json.dumps({'id': 'd' * 64, 'status': 'queued'}))
            else:
                route.fulfill(status=200, content_type='application/json', body=json.dumps({'jobs': []}))

        page.route('**/api/automation', submit)
        page.get_by_label('Target role').fill('Python Backend Developer')
        page.get_by_label('Upload Files').check()
        page.locator('#auto-file').set_input_files([
            {'name': 'education.txt', 'mimeType': 'text/plain', 'buffer': b'Example College diploma'},
            {'name': 'certificate.png', 'mimeType': 'image/png', 'buffer': b'fixture image bytes'}])
        # The upload area names the chosen files, centred under Choose Files (approved mockup).
        self.assertEqual(page.locator('#auto-file-name').inner_text(), '2 files: education.txt, certificate.png')
        page.locator('#auto-consent').check()
        with page.expect_request(lambda request: request.method == 'POST' and request.url.endswith('/api/automation')) as sent:
            page.get_by_role('button', name=re.compile(r'^(?:Create|Generate) Resume$')).click()
        payload = sent.value.post_data_json
        self.assertEqual([item['extension'] for item in payload['documents']], ['txt', 'png'])
        self.assertNotIn('candidate', payload)
        page.close()

    def test_search_filters_and_pagination(self):
        page = self.open(viewport={'width': 1440, 'height': 900})
        rows = page.locator('#auto-job-list > li')
        size = rows.count()
        pages = -(-15 // size)
        self.assertEqual(page.locator('#auto-page').inner_text(), f'Showing 1 – {size} of 15 resumes')
        self.assertEqual(rows.first.get_attribute('data-status'), 'needs_input', 'rows needing input come first')
        self.assertEqual(page.locator('#auto-pages button').count(), min(pages, 5))
        self.assertEqual(page.locator('#auto-pages [aria-current=page]').inner_text(), '1')
        first_page = rows.evaluate_all('items => items.map(item => item.dataset.id)')
        page.get_by_role('button', name='Next page').click()
        self.assertEqual(page.locator('#auto-page').inner_text(), f'Showing {size + 1} – {min(15, 2 * size)} of 15 resumes')
        self.assertEqual(rows.count(), min(size, 15 - size), 'every page holds the same number of cards')
        self.assertFalse(set(first_page) & set(rows.evaluate_all('items => items.map(item => item.dataset.id)')))
        page.get_by_role('button', name=f'Page {pages}', exact=True).click()
        self.assertEqual(rows.count(), 15 - (pages - 1) * size)
        self.assertTrue(page.get_by_role('button', name='Next page').is_disabled())
        page.get_by_role('button', name='Page 2', exact=True).click()
        self.assertEqual(page.locator('#auto-page').inner_text(), f'Showing {size + 1} – {min(15, 2 * size)} of 15 resumes')
        page.get_by_label('Search resumes').fill('Candidate 07')
        self.assertEqual(rows.count(), 1)
        self.assertIn('Candidate 07 Example', rows.first.inner_text())
        self.assertIn('Java Backend Developer', rows.first.inner_text())
        self.assertTrue(page.locator('#auto-pager').is_hidden(), 'no page numbers for one page')
        page.get_by_label('Search resumes').fill('')
        page.get_by_label('Filter by job role').select_option('Angular Developer')
        titles = rows.evaluate_all('items => items.map(item => item.querySelector(".auto-meta").textContent)')
        self.assertTrue(titles and all('Angular Developer' in title for title in titles), titles)
        page.get_by_label('Filter by job role').select_option('')
        page.get_by_label('Filter by status').select_option('needs_input')
        self.assertEqual(rows.count(), 1)
        page.get_by_label('Filter by status').select_option('complete')
        self.assertEqual(page.locator('#auto-page').inner_text(), f'Showing 1 – {min(size, 12)} of 12 resumes')
        page.close()

    def test_every_action_and_regeneration(self):
        page = self.open(viewport={'width': 1366, 'height': 768})
        page.get_by_label('Filter by status').select_option('complete')
        row = page.locator('#auto-job-list > li[data-status="complete"]').first
        # Download PDF, Preview and Details are on the card; the rest are in its three-dot menu.
        actions = (('Download PDF', 'name=resume.pdf&download=1'), ('Preview PDF', 'name=resume.pdf'),
                   ('Download LaTeX', 'name=main.tex&download=1'), ('Download Overleaf PDF', 'name=overleaf.pdf&download=1'),
                   ('Open Overleaf project', 'https://www.overleaf.com/project/abc03'))
        for name, fragment in actions:
            with self.subTest(action=name):
                if name == 'Download LaTeX':
                    row.get_by_role('button', name='More actions for Candidate 03 Example').click()
                link = row.get_by_role('link', name=name, exact=True)
                self.assertTrue(link.is_visible())
                self.assertIn(fragment, link.get_attribute('href'))
        page.keyboard.press('Escape')
        self.assertIn('ATS 63', row.locator('.auto-score').inner_text())
        self.assertIn('Complete', row.locator('strong').inner_text())
        details = row.get_by_role('button', name='Details')
        details.click()
        self.assertTrue(row.locator('.auto-ats').is_visible())
        row.locator('.auto-ats summary').click()
        self.assertEqual(row.locator('.auto-ats tr').count(), 8, 'the explainable ATS breakdown')
        row.get_by_role('button', name='Hide details').click()
        self.assertTrue(row.locator('.auto-ats').is_hidden())
        row.get_by_role('button', name='More actions for Candidate 03 Example').click()
        row.locator('.auto-menu').get_by_role('button', name='Regenerate', exact=True).click()
        self.assertTrue(row.locator('.auto-menu').is_hidden(), 'choosing an item closes the menu')
        field = row.get_by_label('Regenerate for another role')
        self.assertTrue(field.evaluate('el => el === document.activeElement'), 'Regenerate opens and focuses the role')
        field.fill('Node.js Developer')
        with page.expect_request('**/api/automation/regenerate'):
            row.locator('.auto-regenerate').get_by_role('button', name='Regenerate').click()
        self.assertEqual(self.posts[-1], {'id': '03' + 'f' * 62, 'role': 'Node.js Developer'})
        page.close()

    def test_ai_edit_previews_changes_and_applies_only_the_ticked_ones(self):
        from playwright.sync_api import expect
        page = self.open(viewport={'width': 1440, 'height': 900})
        sent = {}
        proposal = {'id': 'c' * 64, 'candidate': 'Candidate 03 Example', 'role': 'React.js Developer', 'keywords': ['React'],
                    'gaps': ['Kafka'], 'edits': [
                        {'path': 'education.0.end', 'label': 'End (Example University)', 'old': '2024', 'new': '2026'},
                        {'path': 'skills.+', 'label': 'Skill (added)', 'old': '', 'new': 'Docker'}]}

        def preview(route):
            sent['preview'] = json.loads(route.request.post_data)
            route.fulfill(status=200, content_type='application/json', body=json.dumps(proposal))

        def apply(route):
            sent['apply'] = json.loads(route.request.post_data)
            route.fulfill(status=202, content_type='application/json', body=json.dumps({'id': 'd' * 64, 'status': 'queued'}))
        page.route('**/api/automation/edit-preview', preview)
        page.route('**/api/automation/edit-apply', apply)
        row = page.locator('#auto-job-list > li[data-status="complete"]').first
        row.get_by_role('button', name=re.compile('^AI Edit')).click()
        dialog = page.locator('#auto-edit-dialog')
        expect(dialog).to_be_visible()
        dialog.get_by_label('Correction').fill("Change the graduation year from 2024 to 2026 and add Docker to skills")
        dialog.get_by_role('button', name='Preview changes').click()
        first = dialog.locator('.auto-compare-table tr').nth(1)
        self.assertEqual([first.locator('td').nth(i).inner_text() for i in (1, 2, 3)],
                         ['End (Example University)', '2024', '2026'], 'original vs edited, before approval')
        expect(dialog).to_contain_text('Skill gaps (not in the verified facts, so not added): Kafka')
        self.assertEqual(sent['preview']['id'], row.get_attribute('data-id'), 'opened from the card: that resume')
        dialog.locator('.auto-edit-changes input[type=checkbox]').nth(1).uncheck()
        dialog.get_by_role('button', name='Apply and regenerate').click()
        expect(dialog).to_be_hidden()
        self.assertEqual(sent['apply'], {'id': 'c' * 64, 'edits': [proposal['edits'][0]], 'keywords': ['React'],
                                         'strengths': []})
        expect(page.locator('#auto-delete-status')).to_contain_text('The original is kept')
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def test_ai_edit_is_a_full_screen_sheet_on_a_phone(self):
        page = self.open(**self.playwright.devices['iPhone 13'])
        row = page.locator('#auto-job-list > li[data-status="complete"]').first
        row.get_by_role('button', name=re.compile('^AI Edit')).click()
        dialog = page.locator('#auto-edit-dialog')
        box, width = dialog.bounding_box(), page.evaluate('innerWidth')
        self.assertLessEqual(abs(box['width'] - width), 1, 'the sheet spans the phone')
        for name in ('Preview changes', 'Cancel'):
            self.assertGreaterEqual(dialog.get_by_role('button', name=name).bounding_box()['height'], 44)
        self.assertRegex(page.locator('#auto-edit-for').inner_text(), r'^Editing Candidate \d+ Example', 'that resume, no choice')
        self.assertTrue(page.locator('#auto-edit-choose').is_hidden())
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def test_an_edited_version_is_compared_with_its_original_on_a_phone(self):
        from playwright.sync_api import expect
        jobs = fake_jobs(4)
        done = next(job for job in jobs if job['status'] == 'complete')
        done['edited_from'] = 'f' * 64
        page = self.open(jobs, **self.playwright.devices['iPhone 13'])
        page.route('**/api/automation/compare', lambda route: route.fulfill(status=200, content_type='application/json', body=json.dumps({
            'original': {'id': 'f' * 64, 'role': 'Java Developer', 'updated': 1, 'ats': 88},
            'edited': {'id': done['id'], 'role': 'Java Backend Developer', 'updated': 2, 'ats': 94},
            'notes': ['Edited by you: End (Example University): 2024 -> 2026.'],
            'changes': [{'field': 'End (Example University)', 'original': '2024', 'edited': '2026'}]})))
        row = page.locator(f'#auto-job-list > li[data-id="{done["id"]}"]')
        row.locator('.auto-kebab').click()
        row.get_by_role('button', name=re.compile('^Compare with original')).click()
        dialog = page.locator('#auto-compare-dialog')
        expect(dialog).to_contain_text('End (Example University)')
        expect(dialog).to_contain_text('ATS 88')
        expect(dialog).to_contain_text('ATS 94')
        expect(dialog).to_contain_text('Java Backend Developer')
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def test_ai_drafts_and_projects_are_reviewed_in_one_card(self):
        from playwright.sync_api import expect
        jobs = fake_jobs(4)
        jobs[0].update(stage='Review AI drafts for GCP Cloud Engineer', role='GCP Cloud Engineer',
                       error='AI drafted GCP Cloud Engineer content from your job titles and dates. Keep what you '
                             'actually did, edit anything, then confirm once.',
                       questions=[{'id': 'experience.0.bullets', 'field': 'bullets', 'drafted': True,
                                   'label': 'Work as Cloud Engineer at Example Health (AI draft)', 'explanation': 'Keep only what you did.',
                                   'value': 'Deployed services to Cloud Run with Terraform.\nProvisioned Compute Engine instances.'},
                                  {'id': 'experience.1.bullets', 'field': 'bullets', 'drafted': True,
                                   'label': 'Work as Associate Engineer at Sample Systems (AI draft)', 'explanation': 'Keep only what you did.',
                                   'value': 'Maintained Docker images on Google Cloud.\nWrote Terraform modules.'},
                                  {'id': 'skills', 'field': 'skills', 'drafted': True, 'label': 'Skills for GCP Cloud Engineer (AI draft)',
                                   'explanation': 'Keep only tools you have used.', 'value': 'Google Cloud, Terraform, Cloud Run'}],
                       proposals=[{'name': 'Practice API on Cloud Run', 'problem': 'Fictional.', 'architecture': 'Cloud Run.',
                                   'features': [], 'responsibilities': 'Build it.', 'stack': ['Cloud Run', 'Terraform'],
                                   'bullets': ['Deployed a practice API to Cloud Run with Terraform.']}],
                       certifications=['Google Cloud Associate Cloud Engineer', 'HashiCorp Certified: Terraform Associate'])
        page = self.open(jobs=jobs, viewport={'width': 1366, 'height': 768})
        row = page.locator('#auto-job-list > li[data-status="needs_input"]')
        work = row.get_by_label('Work as Cloud Engineer at Example Health (AI draft)')
        expect(work).to_have_value('Deployed services to Cloud Run with Terraform.\nProvisioned Compute Engine instances.')
        self.assertEqual(work.evaluate('el => el.tagName'), 'TEXTAREA')
        self.assertEqual(row.locator('form').count(), 1, 'drafts and projects share one card')
        self.assertEqual(row.get_by_role('button', name='Confirm and continue').count(), 1)
        self.assertTrue(row.locator('label.auto-drafted').first.is_visible(), 'drafts are marked as AI drafts')
        work.fill('Deployed services to Cloud Run with Terraform.')
        row.get_by_label('Work as Associate Engineer at Sample Systems (AI draft)').fill('')  # leave this job without lines
        # A suggested project starts undecided: it is included only by an explicit choice; the candidate skips it.
        expect(row.get_by_label('I built this: include it')).not_to_be_checked()
        expect(row.get_by_label('Skip')).not_to_be_checked()
        row.get_by_label('Skip').check()
        # Certifications are recommendations: unticked until the candidate says they completed one.
        expect(row.get_by_label('Google Cloud Associate Cloud Engineer')).not_to_be_checked()
        row.get_by_label('Google Cloud Associate Cloud Engineer').check()
        row.get_by_label('Other certifications (one per line)').fill('Udemy: Cloud Run Fundamentals')
        with page.expect_request('**/api/automation/answer'):
            row.get_by_role('button', name='Confirm and continue').click()
        self.assertEqual(self.posts[-1], {'id': jobs[0]['id'], 'answers': {
            'experience.0.bullets': 'Deployed services to Cloud Run with Terraform.', 'experience.1.bullets': '',
            'skills': 'Google Cloud, Terraform, Cloud Run'}, 'decisions': [{'include': False}],
            'certifications': ['Google Cloud Associate Cloud Engineer', 'Udemy: Cloud Run Fundamentals']})
        page.close()

    def test_an_applications_drafted_lines_arrive_unticked_beside_the_candidates_own(self):
        from playwright.sync_api import expect
        jobs = fake_jobs(2)
        own = 'Launched EC2 instances and configured security groups.'
        drafts = ['Configured EC2 instances with Auto Scaling groups for load balancing and high availability.',
                  'Deployed IAM roles and policies to manage permissions for EC2 instances and S3 access.']
        jobs[0].update(stage='Review AI drafts for AWS Cloud Engineer', role='AWS Cloud Engineer',
                       error='AI drafted work lines. Then confirm once.',
                       questions=[{'id': 'experience.0.bullets', 'field': 'bullets', 'drafted': True,
                                   'label': 'Work as Cloud Intern at Example Cloud Academy (AI draft)',
                                   'explanation': 'Tick only work the candidate actually did.', 'value': own,
                                   'suggestions': drafts,
                                   'suggestions_legend': 'AI-drafted lines (tick only work the candidate actually did)'}])
        page = self.open(jobs=jobs, viewport={'width': 390, 'height': 844})
        row = page.locator('#auto-job-list > li[data-status="needs_input"]')
        expect(row.get_by_label('Work as Cloud Intern at Example Cloud Academy (AI draft)')).to_have_value(own)
        expect(row.get_by_text('AI-drafted lines (tick only work the candidate actually did)')).to_be_visible()
        for line in drafts:
            expect(row.get_by_label(line)).not_to_be_checked()
        row.get_by_label(drafts[1]).check()
        with page.expect_request('**/api/automation/answer'):
            row.get_by_role('button', name='Confirm and continue').click()
        self.assertEqual(self.posts[-1]['answers'], {'experience.0.bullets': own + '\n' + drafts[1]})
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def test_a_ticked_line_asks_for_each_fact_the_details_never_state(self):
        """What a suggested line adds is named beside it; a tool found nowhere in the candidate's details gets its own
        unticked box, only while its line is ticked; and only the confirmed ones are sent."""
        from playwright.sync_api import expect
        jobs = fake_jobs(2)
        lines = ['Developed Jenkins pipelines using Groovy to automate testing and deployment of services.',
                 'Automated load balancing and DNS updates with Terraform for the staging environment.',
                 'Wrote runbooks that explain how to restart each service after a failed release.']
        jobs[0].update(stage='Review AI drafts for DevOps Engineer', role='DevOps Engineer', error='Then confirm once.',
                       questions=[{'id': 'experience.0.bullets', 'field': 'bullets', 'drafted': True, 'value': '',
                                   'label': 'Work as DevOps Engineer at Example Systems (AI draft)',
                                   'explanation': 'Tick only work the candidate actually did.', 'suggestions': lines,
                                   'suggestions_legend': 'AI-drafted lines (tick only work the candidate actually did)',
                                   'suggestion_facts': [['Jenkins', 'Groovy'], ['Terraform', 'DNS'], []],
                                   'confirm_facts': ['Groovy', 'DNS']}],
                       proposals=[{'name': 'Practice Cluster', 'problem': 'Fictional.', 'architecture': 'One node.',
                                   'features': [], 'responsibilities': 'Build it.', 'stack': ['Docker', 'Helm'],
                                   'bullets': ['Packaged a practice service as a Helm chart.'], 'added': ['Helm']}])
        page = self.open(jobs=jobs, viewport={'width': 390, 'height': 844})
        row = page.locator('#auto-job-list > li[data-status="needs_input"]')
        facts = row.locator('.auto-pick-facts')
        notes = row.locator('.auto-picks .auto-pick-adds')
        self.assertEqual(notes.all_text_contents(), ['Adds: Jenkins, Groovy', 'Adds: Terraform, DNS'])
        expect(row.locator('.auto-proposal .auto-pick-adds')).to_contain_text('not in the candidate\u2019s details: Helm')
        expect(facts).to_be_hidden()
        row.get_by_label(lines[2]).check()
        expect(facts).to_be_hidden()  # that line adds nothing
        row.get_by_label(lines[0]).check()
        row.get_by_label(lines[1]).check()
        expect(facts).to_be_visible()
        boxes = facts.locator('input[type=checkbox]')
        self.assertEqual([boxes.nth(i).get_attribute('value') for i in range(boxes.count())], ['Groovy', 'DNS'])
        self.assertFalse(any(boxes.nth(i).is_checked() for i in range(2)), 'nothing is confirmed in advance')
        facts.get_by_label('Groovy').check()
        facts.get_by_label('DNS').check()
        row.get_by_label(lines[0]).uncheck()
        self.assertEqual(boxes.count(), 1, 'a fact is asked only while its line is ticked')
        row.get_by_label(lines[0]).check()
        expect(facts.get_by_label('Groovy')).not_to_be_checked()  # and is confirmed again when the line comes back
        row.get_by_label('Skip').check()
        with page.expect_request('**/api/automation/answer'):
            row.get_by_role('button', name='Confirm and continue').click()
        self.assertEqual(self.posts[-1]['answers'], {'experience.0.bullets': '\n'.join(lines)})
        self.assertEqual(self.posts[-1]['facts_confirmed'], {'experience.0.bullets': ['DNS']})
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def test_note_readings_are_one_optional_group_and_only_changes_are_sent(self):
        """The candidate's short notes as lines (resume_bot.readings), in one group: a reading used without asking is
        preselected beside "Keep my words"; a note to choose starts on "Keep my words". Only what differs is sent."""
        from playwright.sync_api import expect
        jobs = fake_jobs(2)
        jobs[0].update(stage='Review AI drafts for Data Analyst', role='Data Analyst', error='Then confirm once.', questions=[],
                       note_readings=[
                           {'note': 'seat picker for bus booking site', 'place': 'UI Developer',
                            'readings': ['Developed a seat picker for a bus booking site.'],
                            'use': 'Developed a seat picker for a bus booking site.'},
                           {'note': 'release nights', 'place': 'Support Engineer',
                            'readings': ['Supported release nights.', 'Ran release nights.'], 'use': ''}])
        page = self.open(jobs=jobs, viewport={'width': 390, 'height': 844})
        row = page.locator('#auto-job-list > li[data-status="needs_input"]')
        group = row.get_by_role('group', name='Your short notes as resume lines (optional)')
        expect(group).to_be_visible()
        self.assertTrue(group.get_by_label('Developed a seat picker for a bus booking site.').is_checked())
        notes = group.locator('.auto-reading')
        self.assertTrue(notes.nth(1).get_by_label('Keep my words').is_checked(), 'nothing is chosen for the candidate')
        with page.expect_request('**/api/automation/answer'):
            row.get_by_role('button', name='Continue').click()
        self.assertNotIn('readings_chosen', self.posts[-1], 'the defaults need no answer')
        notes.nth(0).get_by_label('Keep my words').check()
        notes.nth(1).get_by_label('Ran release nights.').check()
        with page.expect_request('**/api/automation/answer'):
            row.get_by_role('button', name='Continue').click()
        self.assertEqual(self.posts[-1]['readings_chosen'], {'seat picker for bus booking site': '',
                                                             'release nights': 'Ran release nights.'})
        self.assertEqual(self.posts[-1]['answers'], {})
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def test_details_are_added_to_an_own_line_only_when_ticked(self):
        """The candidate's own short lines are shown with details to tick: none is ticked in advance, the line shows how it
        will read (the very sentence the server composes), and only the ticked details are sent. The box is not changed."""
        from playwright.sync_api import expect
        from resume_bot.detail import as_offered, with_details
        jobs = fake_jobs(2)
        own = ['Cached lot details in Redis.', 'Wrote Espresso tests for the inspection flow']
        offered = as_offered({own[0]: ['expiry times', 'fallback to the database', 'key naming rules'],
                              own[1]: ['view matchers', 'idling resources']}, own)
        offered.append({'line': 'Built app screens in Jetpack Compose.', 'lead': 'with', 'details': ['lazy lists', 'screen previews'],
                        'suggested': True})
        jobs[0].update(stage='Review AI drafts for Android Developer', role='Android Developer', error='Then confirm once.',
                       questions=[{'id': 'experience.0.bullets', 'field': 'bullets', 'drafted': True, 'value': '\n'.join(own),
                                   'label': 'Work as Engineer at Example Systems', 'explanation': 'Tick what is true.',
                                   'line_details': offered}])
        page = self.open(jobs=jobs, viewport={'width': 390, 'height': 844})
        row = page.locator('#auto-job-list > li[data-status="needs_input"]')
        parts = row.locator('.auto-own-line')
        self.assertEqual(parts.count(), 3)
        expect(row.get_by_role('group', name=re.compile('^Usual work with these tools'))).to_contain_text('Built app screens in Jetpack Compose.')
        self.assertEqual(row.locator('.auto-details input:checked').count(), 0, 'nothing is ticked in advance')
        first = parts.nth(0)
        for detail in ('expiry times', 'key naming rules'):
            first.get_by_label(detail).check()
        expect(first.locator('.auto-own-text')).to_have_text(with_details(own[0], ['expiry times', 'key naming rules']))
        first.get_by_label('key naming rules').uncheck()
        expect(first.locator('.auto-own-text')).to_have_text(with_details(own[0], ['expiry times']))
        second = parts.nth(1)
        second.get_by_label('view matchers').check()
        expect(second.locator('.auto-own-text')).to_have_text(with_details(own[1], ['view matchers']))
        second.get_by_label('view matchers').uncheck()
        expect(second.locator('.auto-own-text')).to_have_text(own[1])  # as it was written
        usual = parts.nth(2)
        usual.get_by_label('lazy lists').check()
        expect(usual.locator('.auto-own-text')).to_have_text('Built app screens in Jetpack Compose, with lazy lists.')
        self.assertGreaterEqual(first.locator('label').first.bounding_box()['height'], 32, 'easy to tap')
        with page.expect_request('**/api/automation/answer'):
            row.get_by_role('button', name='Confirm and continue').click()
        self.assertEqual(self.posts[-1]['answers'], {'experience.0.bullets': '\n'.join(own)})
        self.assertEqual(self.posts[-1]['details_confirmed'], {'experience.0.bullets': {'0': ['expiry times'], '2': ['lazy lists']}})
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def signed_in(self, account, operator, summary_status, **context):
        """The dashboard as ``account`` sees it: the session answer says whether it is an operator, and the summary
        (the Candidates badge) answers ``summary_status``. Counts the summary requests in self.summaries."""
        page = self.browser.new_page(**context)
        self.summaries = 0

        def session(route):
            body = route.fetch().json()
            body.update(account=account, operator=operator)
            route.fulfill(status=200, content_type='application/json', body=json.dumps(body))

        def summary(route):
            self.summaries += 1
            body = {'not_started': 2} if summary_status == 200 else {'error': 'An operator account is required for this route.'}
            route.fulfill(status=summary_status, content_type='application/json', body=json.dumps(body))

        def jobs(route):
            if route.request.method != 'GET':
                return route.continue_()
            route.fulfill(status=200, content_type='application/json', body=json.dumps({'jobs': fake_jobs(3)}))
        page.route('**/api/session', session)
        page.route('**/api/intake/summary', summary)
        page.route('**/api/automation', jobs)
        page.goto(self.origin)
        page.locator('#auto-job-list > li').first.wait_for()
        deadline = time.monotonic() + 10
        while not self.summaries and time.monotonic() < deadline:
            page.wait_for_timeout(100)
        page.wait_for_timeout(300)
        return page

    def test_an_operators_tabs_survive_a_failing_summary_and_name_the_account(self):
        from playwright.sync_api import expect
        # The summary fails as it does while the dashboard restarts or the tunnel drops: only its 404 (not an operator)
        # may hide the tabs, so the operator keeps History and Candidates.
        for status in (502, 503, 500):
            with self.subTest(status=status):
                page = self.signed_in('admin@example.com', True, status, viewport={'width': 1366, 'height': 768})
                self.assertGreaterEqual(self.summaries, 1)
                expect(page.locator('#auto-history-link')).to_be_visible()
                expect(page.locator('#auto-candidates-link')).to_be_visible()
                expect(page.locator('#auto-account')).to_have_text('Signed in as admin@example.com')
                page.locator('#auto-history-link').click()
                expect(page.locator('#history')).to_be_visible()
                expect(page.locator('#auto-jobs')).to_be_hidden()
                page.close()

    def test_another_account_sees_my_resumes_only_and_which_account_it_is(self):
        from playwright.sync_api import expect
        email = 'former.administrator.address@example.com'
        page = self.signed_in(email, False, 404, **self.playwright.devices['iPhone 13'])
        expect(page.locator('#auto-account')).to_have_text('Signed in as ' + email)
        expect(page.locator('#auto-history-link')).to_be_hidden()
        expect(page.locator('#auto-candidates-link')).to_be_hidden()
        page.evaluate("location.hash = '#history'")   # History stays closed to it
        page.wait_for_timeout(200)
        expect(page.locator('#history')).to_be_hidden()
        expect(page.locator('#auto-jobs')).to_be_visible()
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def test_skill_suggestions_select_all_needs_confirmation_of_use(self):
        """Select all / Deselect all reach every category, also outside the visible area; the count follows; nothing
        is selected by default; and ticked skills are sent only after the candidate's use is confirmed."""
        from playwright.sync_api import expect
        jobs = fake_jobs(4)
        groups = [{'name': f'Category {n}', 'items': [f'Tool {n}{letter}' for letter in 'ABCDEF']} for n in range(1, 7)]
        names = [item for group in groups for item in group['items']]
        jobs[0].update(stage='Review AI drafts for Full Stack Developer', role='Full Stack Developer',
                       error='Keep what you actually did, then confirm once.',
                       questions=[{'id': 'skills', 'field': 'skills', 'drafted': True, 'value': 'Python, Django',
                                   'label': 'Skills for Full Stack Developer (AI draft)',
                                   'explanation': 'Keep only tools you have used.',
                                   'suggestions': names, 'suggestion_groups': groups}])
        page = self.open(jobs=jobs, viewport={'width': 390, 'height': 500})
        row = page.locator('#auto-job-list > li[data-status="needs_input"]')
        disclosure = row.locator('.auto-optional summary')
        expect(disclosure).to_have_text('Additional skills (optional)')
        expect(row.locator('.auto-picks')).to_be_hidden()
        disclosure.click()
        picks = row.locator('.auto-picks')
        boxes = picks.locator('input[name=skill_suggestion]')
        count = picks.locator('.auto-pick-count')
        confirmed = picks.get_by_label('The candidate has actually used every selected or added technology')
        self.assertEqual(boxes.count(), 36)
        expect(count).to_have_text('0 of 36 selected')
        self.assertEqual(sum(boxes.nth(i).is_checked() for i in range(36)), 0, 'no suggestion is preselected')
        expect(confirmed).to_be_hidden()
        last = boxes.nth(35)
        self.assertFalse(page.evaluate('el => el.getBoundingClientRect().top < innerHeight', last.element_handle()),
                         'the last category starts outside the visible area')
        picks.get_by_role('button', name='Select all', exact=True).click()
        expect(count).to_have_text('36 of 36 selected')
        expect(disclosure).to_have_text('Additional skills (36 selected)')
        self.assertTrue(all(boxes.nth(i).is_checked() for i in range(36)), 'every category, in view or not')
        expect(confirmed).to_be_visible()
        expect(confirmed).not_to_be_checked()   # selecting is not confirming
        # Individual choices still work: untick one in the first and one in the last category.
        boxes.nth(0).uncheck()
        last.uncheck()
        expect(count).to_have_text('34 of 36 selected')
        submit = row.get_by_role('button', name='Confirm and continue')
        submit.click()
        expect(row.locator('.field-error')).to_contain_text('has actually used every selected or added')
        self.assertEqual(self.posts, [], 'nothing is sent before the use is confirmed')
        confirmed.check()
        boxes.nth(0).check()   # a larger selection must be confirmed again
        expect(count).to_have_text('35 of 36 selected')
        expect(confirmed).not_to_be_checked()
        picks.get_by_role('button', name='Deselect all').click()
        expect(count).to_have_text('0 of 36 selected')
        self.assertEqual(sum(boxes.nth(i).is_checked() for i in range(36)), 0)
        expect(confirmed).to_be_hidden()
        boxes.nth(7).check()
        last.check()
        confirmed.check()
        with page.expect_request('**/api/automation/answer'):
            submit.click()
        self.assertEqual(self.posts[-1]['answers'], {'skills': 'Python, Django, Tool 2B, Tool 6F'})
        self.assertIs(self.posts[-1].get('skills_confirmed'), True, 'the confirmation of use reaches the server')
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def test_a_skill_typed_beyond_the_candidates_own_needs_confirmation_of_use(self):
        """Without suggestions, a skill typed into the box beyond the candidate's own asks for the same explicit
        confirmation; the candidate's own skills alone never do."""
        from playwright.sync_api import expect
        jobs = fake_jobs(4)
        jobs[0].update(stage='Review AI drafts for Full Stack Developer', role='Full Stack Developer',
                       error='Keep what you actually did, then confirm once.',
                       questions=[{'id': 'skills', 'field': 'skills', 'drafted': False, 'value': 'Python, Django',
                                   'label': 'Skills for Full Stack Developer', 'explanation': 'List the tools.',
                                   'suggestions': [], 'suggestion_groups': []}])
        page = self.open(jobs=jobs, viewport={'width': 390, 'height': 700})
        row = page.locator('#auto-job-list > li[data-status="needs_input"]')
        field = row.locator('[name=skills]')
        confirmed = row.get_by_label('The candidate has actually used every selected or added technology')
        expect(confirmed).to_be_hidden()
        self.assertEqual(row.get_by_role('button', name='Select all').count(), 0, 'no suggestions, no selection bar')
        field.fill('Python, Django, Docker')
        expect(confirmed).to_be_visible()
        submit = row.get_by_role('button', name='Continue')
        submit.click()
        expect(row.locator('.field-error')).to_contain_text('has actually used every selected or added')
        self.assertEqual(self.posts, [], 'nothing is sent before the use is confirmed')
        confirmed.check()
        with page.expect_request('**/api/automation/answer'):
            submit.click()
        self.assertEqual(self.posts[-1]['answers'], {'skills': 'Python, Django, Docker'})
        self.assertIs(self.posts[-1].get('skills_confirmed'), True)
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth - innerWidth'), 0)
        page.close()

    def test_delete_one_and_delete_all_need_explicit_confirmation(self):
        from playwright.sync_api import expect
        page = self.open(viewport={'width': 1366, 'height': 768}, permissions=['clipboard-read', 'clipboard-write'])
        dialogs, answers = [], iter([False, True])
        page.on('dialog', lambda d: (dialogs.append(d.message), d.accept() if next(answers) else d.dismiss()))
        rows = page.locator('#auto-job-list > li')
        status_filter = page.get_by_label('Filter by status')
        for status, choice, has_delete in (('needs_input', 'needs_input', True), ('processing', 'active', False),
                                           ('blocked', 'blocked', True), ('complete', 'complete', True)):
            with self.subTest(status=status):
                status_filter.select_option(choice)
                row = page.locator(f'#auto-job-list > li[data-status="{status}"]').first
                menu = row.locator('.auto-kebab')
                self.assertEqual(menu.count(), int(has_delete), 'a resume being prepared has no menu')
                if has_delete:
                    menu.click()
                    self.assertEqual(row.get_by_role('button', name='Delete', exact=False).count(), 1)
                    page.keyboard.press('Escape')
        card_03 = page.locator('#auto-job-list > li[data-id^="03"]')
        delete_03 = card_03.get_by_role('button', name='Delete Candidate 03 Example')
        card_03.locator('.auto-kebab').click()
        delete_03.click()  # cancelled in the browser's confirmation: no request at all
        page.wait_for_timeout(300)
        self.assertEqual(self.posts, [])
        self.assertIn('Permanently delete Candidate 03 Example', dialogs[0])
        self.assertIn('cannot be undone', dialogs[0])
        card_03.locator('.auto-kebab').click()
        with page.expect_request('**/api/automation/delete'):
            delete_03.click()  # confirmed
        expect(page.locator('#auto-delete-status')).to_have_text('Permanently deleted 1 resume.')
        self.assertEqual(self.posts, [{'id': '03' + 'f' * 62, 'confirm': 'DELETE'}])
        expect(page.locator('#auto-job-list > li[data-id^="03"]')).to_have_count(0)
        expect(page.locator('#auto-count')).to_have_text('14')
        status_filter.select_option('')

        dialog = page.locator('#auto-delete-dialog')
        confirm = dialog.get_by_role('button', name='Permanently delete all')
        phrase = dialog.get_by_label('Type DELETE ALL to confirm')
        page.get_by_role('button', name='Delete All', exact=True).click()
        expect(dialog).to_be_visible()
        for typed in ('', 'delete all', 'DELETE AL', 'DELETE ALL '):
            phrase.fill(typed)
            expect(confirm).to_be_disabled()
        phrase.press('Enter')  # submitting without the exact phrase does nothing
        dialog.get_by_role('button', name='Cancel').click()
        expect(dialog).to_be_hidden()
        self.assertEqual(len(self.posts), 1, 'cancel sends nothing')
        page.get_by_role('button', name='Delete All', exact=True).click()
        expect(phrase).to_have_value('')
        # The Copy button beside the phrase copies exactly "DELETE ALL" and says so, but never types it:
        # the field stays empty and Delete stays disabled until the phrase is entered.
        copy = dialog.get_by_role('button', name='Copy DELETE ALL')
        expect(copy).to_be_visible()
        # One line, in reading order: "Type", DELETE ALL, the copy icon, "to confirm" (production first showed the
        # prompt stacked over three lines by the dialog's grid label style).
        parts = [dialog.locator('.auto-delete-prompt label').first, dialog.locator('.auto-delete-code'), copy,
                 dialog.locator('.auto-delete-prompt label').last]
        boxes = [part.bounding_box() for part in parts]
        middles = [box['y'] + box['height'] / 2 for box in boxes]
        self.assertLess(max(middles) - min(middles), 8, boxes)
        self.assertEqual([box['x'] for box in boxes], sorted(box['x'] for box in boxes), boxes)
        self.assertLess(boxes[2]['x'] - (boxes[1]['x'] + boxes[1]['width']), 16, 'icon sits right beside DELETE ALL')
        self.assertEqual(phrase.evaluate('input => input.labels.length'), 2)
        copy.click()
        expect(dialog.locator('#auto-delete-copied')).to_have_text('Copied!')
        self.assertEqual(page.evaluate('navigator.clipboard.readText()'), 'DELETE ALL')
        expect(phrase).to_have_value('')
        expect(confirm).to_be_disabled()
        expect(dialog).to_be_visible()
        self.assertEqual(len(self.posts), 1, 'copying sends nothing')
        expect(dialog.locator('#auto-delete-copied')).to_have_text('', timeout=4000)
        phrase.focus()
        page.keyboard.press('Control+V')  # paste what the button copied
        expect(phrase).to_have_value('DELETE ALL')
        expect(confirm).to_be_enabled()
        self.delete_failures.append('ResumeOps is building a resume right now. Nothing was deleted; try again in a minute.')
        confirm.click()
        expect(dialog.locator('#auto-delete-error')).to_have_text(
            'ResumeOps is building a resume right now. Nothing was deleted; try again in a minute.')
        expect(dialog).to_be_visible()
        expect(page.locator('#auto-count')).to_have_text('14')
        with page.expect_request('**/api/automation/delete'):
            confirm.click()
        expect(dialog).to_be_hidden()
        self.assertEqual(self.posts[-1], {'all': True, 'confirm': 'DELETE ALL'})
        expect(page.locator('#auto-delete-status')).to_have_text(
            'Permanently deleted 13 resumes. 1 resume being prepared was kept; delete it when finished.')
        expect(rows).to_have_count(1)
        expect(rows.first).to_have_attribute('data-status', 'processing')
        page.close()

    def test_progress_shows_the_real_stage_and_percent(self):
        page = self.open(viewport={'width': 1920, 'height': 1080})
        running = page.locator('#auto-job-list > li[data-status="processing"]')
        running.wait_for()
        # The live stage and percent are in the resume's card only; no banner above the list repeats them.
        self.assertTrue(page.locator('#auto-status').is_hidden())
        self.assertIn('Compiling LaTeX with pdfLaTeX · 72%', running.inner_text())
        self.assertEqual(running.locator('progress').evaluate('el => el.value'), 72)
        page.close()


if __name__ == '__main__':
    unittest.main()
