"""Live refreshes leave the reader alone on phones, tablets and computers (December 2026: on an iPhone the page
jumped while My Resumes and Candidates refreshed).

My Resumes refreshes every 1.3 seconds and Candidates every 5: a card whose progress, stage or GPU reading changed
is updated in place (the same element, with its open sections, typed text, ticks and focus), and the card the reader
is looking at stays at the same height on screen even when a card above it is rebuilt and grows. Safari has no
scroll anchoring of its own, so these pages are checked with the browser's anchoring turned off, as on an iPhone.
A tablet's address bar showing and hiding never repaginates My Resumes. Every job and application is fictional
(request interception); nothing is processed."""
import json
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
sys.path.insert(0, str(ROOT / 'tests'))
import test_dashboard_layout as layout  # noqa: E402
from test_dashboard_layout import fake_jobs  # noqa: E402
from test_extraction_recovery import browser_or_skip  # noqa: E402

PHONE = {'viewport': {'width': 390, 'height': 664}, 'has_touch': True, 'is_mobile': True}
# Safari (iPhone) keeps no scroll anchor: what the reader sees moves whenever content above it changes height.
NO_ANCHORING = "addEventListener('DOMContentLoaded', () => { document.documentElement.style.overflowAnchor = 'none'; })"
# Where the card the reader is looking at is on screen; compared within 2px (WebKit scrolls in whole device
# pixels, so each correction can round by a fraction of a pixel). The jumps this guards against were 28-266px.
TOP = 'selector => document.querySelector(selector).getBoundingClientRect().top'


def live_job(job):
    now = time.time()
    model = {'requests': 1, 'placement': {'model': 'fixture-model', 'gpu_percent': 71, 'sampled_at': now},
             'gpu_samples': [{'index': 0, 'utilization': 40, 'memory_mib': 5512, 'capacity_mib': 8188}],
             'gpu_sampled_at': now}
    request = {'model': 'fixture-model', 'started': now - 3, 'checked': now, 'state': 'gpu', 'device_available': True}
    draft = {'key': 'draft', 'status': 'processing', 'started': now - 3, 'ai_requests': 1,
             'last_model': 'fixture-model', 'ai_request': request, 'models': {'fixture-model': model}}
    job.update(stage='AI resume generation', percent=60, execution=[draft],
               notice=['Kept the confirmed Java work line.', 'Left out an unconfirmed tool.'])
    return model, request


class LiveRefreshTests(unittest.TestCase):
    # The real dashboard on a temporary workspace, as in test_dashboard_layout.
    setUpClass = classmethod(layout.DashboardLayoutTests.setUpClass.__func__)
    tearDownClass = classmethod(layout.DashboardLayoutTests.tearDownClass.__func__)

    def setUp(self):
        self.playwright, self.browser = browser_or_skip(self)
        self.addCleanup(self.playwright.stop)
        self.addCleanup(self.browser.close)

    def my_resumes(self, jobs, safari=True, **context):
        page = self.browser.new_page(**context)
        if safari:
            page.add_init_script(NO_ANCHORING)
        page.route('**/api/automation', lambda route: route.fulfill(json={'jobs': jobs})
                   if route.request.method == 'GET' else route.abort())
        page.goto(self.origin)
        page.locator('#auto-job-list > li').first.wait_for()
        return page

    def test_what_the_fact_check_kept_off_the_resume_is_shown_without_opening_anything(self):
        from playwright.sync_api import expect

        jobs = fake_jobs(8)
        live_job(jobs[1])
        reason = 'Not printed (Developer at Example Cloud): "Led the team." (leading or mentoring others, which you did not confirm).'
        jobs[1]['notice'] = ['Kept the confirmed Java work line.', reason]
        page = self.my_resumes(jobs, **PHONE)
        try:
            card = page.locator('#auto-job-list > li').nth(1)
            expect(card.locator('.auto-held')).to_contain_text(reason)
            expect(card.locator('.auto-held')).to_be_visible()
            expect(card.get_by_text('AI verification details (1)')).to_be_visible()
        finally:
            page.close()

    def test_live_progress_updates_cards_in_place_and_the_reader_stays_put(self):
        from playwright.sync_api import expect

        jobs = fake_jobs(8)
        model, request = live_job(jobs[1])
        page = self.my_resumes(jobs, **PHONE)
        try:
            cards = page.locator('#auto-job-list > li')
            review, live, stopped, done = cards.nth(0), cards.nth(1), cards.nth(2), cards.nth(3)
            live.locator('.auto-execution > summary').click()
            live.get_by_text('AI verification details (2)').click()
            answer = review.locator('textarea')
            answer.fill('Built payment APIs in Java')
            done.get_by_role('button', name='Details').click()
            done.locator('input[name=role]').fill('Typed target role')
            page.evaluate("for (const li of document.querySelectorAll('#auto-job-list > li')) li.keptElement = true")
            answer.focus()
            answer.evaluate('node => node.setSelectionRange(5, 12)')
            # The reader scrolls down to the fifth card (the focused answer is far above, off screen).
            anchor = '#auto-job-list > li:nth-child(5)'
            page.evaluate('selector => scrollBy(0, document.querySelector(selector).getBoundingClientRect().top - 120)', anchor)
            start = page.evaluate(TOP, anchor)  # (the page may end before the card reaches that height)

            # Live progress, stage and GPU reading change on the running card and on the review card.
            jobs[1].update(percent=73, stage='Writing the experience section')
            model['gpu_samples'][0]['utilization'] = 64
            request['checked'] = time.time()
            jobs[0].update(percent=31, stage='Confirming the Java work line')
            expect(live.locator('.auto-flow-caption')).to_contain_text('Writing the experience section · 73%')
            expect(live.locator('.auto-execution-advanced')).to_contain_text('64% utilization')
            expect(review.locator('.auto-card-progress strong')).to_have_text('31%')
            kept = page.evaluate('''() => [...document.querySelectorAll('#auto-job-list > li')]
                .map(li => Boolean(li.keptElement))''')
            self.assertEqual(kept, [True] * 6, 'live changes update each card in place, never replace it')
            self.assertAlmostEqual(page.evaluate(TOP, anchor), start, delta=2)
            expect(live.locator('.auto-execution')).to_have_attribute('open', '')
            expect(live.locator('.auto-log')).to_have_attribute('open', '')
            expect(answer).to_have_value('Built payment APIs in Java')
            expect(answer).to_be_focused()
            self.assertEqual(answer.evaluate('node => [node.selectionStart, node.selectionEnd]'), [5, 12])
            expect(done.locator('.auto-body')).to_be_visible()
            expect(done.locator('input[name=role]')).to_have_value('Typed target role')

            # A card above the view is rebuilt and grows (a longer reason): what the reader sees does not move.
            jobs[2]['error'] = ' '.join(['The resume did not pass the final fact check, so nothing was published.'] * 6)
            expect(stopped).to_contain_text('nothing was published. The resume did not pass')
            self.assertAlmostEqual(page.evaluate(TOP, anchor), start, delta=2)
            expect(answer).to_be_focused()

            # The running resume finishes: its card is rebuilt as a complete one and keeps the open flow.
            jobs[1].update(status='complete', stage='Verified resume ready', percent=100, revision='candidate-01/done01',
                           overleaf='', regenerable=True, execution=[dict(jobs[1]['execution'][0], status='completed',
                                                                         ended=time.time())])
            jobs[1]['execution'][0].pop('ai_request')
            expect(live).to_have_attribute('data-status', 'complete')
            expect(live.locator('.auto-execution')).to_have_attribute('open', '')
            self.assertAlmostEqual(page.evaluate(TOP, anchor), start, delta=2)
            expect(answer).to_have_value('Built payment APIs in Java')
            expect(answer).to_be_focused()
        finally:
            page.close()

    def test_refreshes_never_focus_or_scroll_on_their_own(self):
        from playwright.sync_api import expect

        jobs = fake_jobs(8)
        live_job(jobs[1])
        page = self.my_resumes(jobs, **PHONE)
        try:
            page.evaluate('scrollTo(0, 0)')
            for percent in (61, 62, 63):
                jobs[1]['percent'] = percent
                expect(page.locator('#auto-job-list > li').nth(1).locator('.auto-card-progress strong')).to_have_text(f'{percent}%')
                self.assertEqual(page.evaluate('scrollY'), 0)
                self.assertEqual(page.evaluate('document.activeElement === document.body'), True)
        finally:
            page.close()

    def test_address_bar_showing_and_hiding_keeps_the_place_and_the_page(self):
        from playwright.sync_api import expect

        # A phone: the toolbar hides (taller view) and returns while the reader is mid-list.
        jobs = fake_jobs(8)
        live_job(jobs[1])
        page = self.my_resumes(jobs, **PHONE)
        try:
            page.evaluate("for (const li of document.querySelectorAll('#auto-job-list > li')) li.keptElement = true")
            anchor = '#auto-job-list > li:nth-child(3)'
            page.evaluate('selector => scrollBy(0, document.querySelector(selector).getBoundingClientRect().top - 150)', anchor)
            start = page.evaluate(TOP, anchor)  # (the page may end before the card reaches that height)
            for height in (724, 664, 724, 664):
                page.set_viewport_size({'width': 390, 'height': height})
                page.wait_for_timeout(250)
                self.assertAlmostEqual(page.evaluate(TOP, anchor), start, delta=2, msg=height)
            self.assertTrue(page.evaluate("[...document.querySelectorAll('#auto-job-list > li')].every(li => li.keptElement)"))
        finally:
            page.close()
        # A touch tablet wide enough for the two-panel layout (an iPad in landscape): the same cards stay on the page.
        # Before, a toolbar-sized change across 840px refitted 3 cards per page to 4 and back.
        page = self.my_resumes(fake_jobs(15), safari=False, viewport={'width': 1024, 'height': 780}, has_touch=True)
        try:
            self.assertTrue(page.evaluate("matchMedia('(pointer: coarse)').matches"))
            shown = page.locator('#auto-page').inner_text()
            first = page.locator('#auto-job-list > li').first.get_attribute('data-id')
            for height in (890, 780, 890):
                page.set_viewport_size({'width': 1024, 'height': height})
                page.wait_for_timeout(400)
                expect(page.locator('#auto-page')).to_have_text(shown)
                self.assertEqual(page.locator('#auto-job-list > li').first.get_attribute('data-id'), first)
        finally:
            page.close()
        # A computer's window made taller still refits the page to the panel (unchanged).
        page = self.my_resumes(fake_jobs(15), safari=False, viewport={'width': 1440, 'height': 700})
        try:
            shown = page.locator('#auto-page').inner_text()
            page.set_viewport_size({'width': 1440, 'height': 1000})
            expect(page.locator('#auto-page')).not_to_have_text(shown)
        finally:
            page.close()

    def test_candidates_rows_refresh_in_place_and_the_reader_stays_put(self):
        from playwright.sync_api import expect

        form = {'full_name': 'Arun Sample', 'email': 'arun.sample@example.test', 'phone': '+91 90000 00000',
                'role': 'Java Backend Developer', 'skills': 'Java, Spring Boot, SQL',
                'work_experience': [{'company': 'Example Co', 'position': 'Developer',
                                     'responsibilities': 'Built APIs\nWrote tests'}]}
        entries = []
        for index, letter in enumerate('ABCDEFGHJKMNPQRS'):
            started = index in (1, 2)
            entries.append({'candidate': 'RO-' + letter * 9 + '2', 'name': f'Arun Sample {index}',
                            'email': 'arun.sample@example.test', 'phone': '+91 90000 00000',
                            'role': 'Java Backend Developer', 'created': time.time() - 3600, 'started': started,
                            'form': form, 'job': {'status': 'processing', 'stage': 'Drafting', 'percent': 40,
                                                  'revision': '', 'id': f'{index}' * 64} if started else None})
        state = {'candidates': entries, 'form_url': 'https://example.test/apply', 'human_check': None,
                 'gpu': {'busy': 1, 'slots': 1}, 'queue': {'paused': False}}
        page = self.browser.new_page(**PHONE)
        page.add_init_script(NO_ANCHORING)
        page.route('**/api/intake/candidates', lambda route: route.fulfill(json=state))
        try:
            page.goto(self.origin + '/candidates')
            rows = page.locator('#cd-rows > tr')
            rows.nth(15).wait_for()
            # The reader opens an application far down the list (above it, rows 1 and 2 are being processed).
            opened = page.locator('#cand-' + entries[13]['candidate'])
            opened.get_by_role('button', name='Details').click()
            expect(page.locator('.cd-details-row')).to_have_count(1)
            hide = opened.get_by_role('button', name='Hide details')
            hide.focus()
            page.evaluate("for (const tr of document.querySelectorAll('#cd-rows > tr')) tr.keptElement = true")
            anchor = '#cand-' + entries[13]['candidate']
            page.evaluate('selector => scrollBy(0, document.querySelector(selector).getBoundingClientRect().top - 100)', anchor)
            start = page.evaluate(TOP, anchor)  # (the page may end before the card reaches that height)

            # Progress and GPU usage change: rows are updated in place.
            entries[1]['job'].update(percent=55, stage='Writing the summary')
            state['gpu'] = {'busy': 0, 'slots': 1}
            expect(page.locator('#cand-' + entries[1]['candidate'])).to_contain_text('Writing the summary', timeout=12000)
            expect(page.locator('#cd-stats')).to_contain_text('0 of 1')
            self.assertTrue(page.evaluate("[...document.querySelectorAll('#cd-rows > tr')].every(tr => tr.keptElement)"))
            self.assertAlmostEqual(page.evaluate(TOP, anchor), start, delta=2)
            expect(hide).to_be_focused()
            expect(page.locator('.cd-details-row')).to_have_count(1)

            # A row above the view stops and is rebuilt, taller (its reason): the view does not move.
            self.assertLess(page.evaluate("document.querySelector('#cand-' + arguments[0]).getBoundingClientRect().bottom"
                                          .replace('arguments[0]', repr(entries[2]['candidate']))), 0)
            entries[2]['job'].update(status='blocked', stage='Stopped',
                                     error=' '.join(['The resume did not pass the final fact check.'] * 8))
            expect(page.locator('#cand-' + entries[2]['candidate'])).to_contain_text('Stopped', timeout=12000)
            self.assertAlmostEqual(page.evaluate(TOP, anchor), start, delta=2)
            expect(hide).to_be_focused()
        finally:
            page.close()

    def test_both_pages_load_the_live_update_script(self):
        for name in ('automation.html', 'candidates.html'):
            html = (ROOT / 'dashboard' / name).read_text(encoding='utf-8')
            self.assertLess(html.index('/live-update.js'), html.index('/automation.js' if name == 'automation.html'
                                                                       else '/candidates.js'), name)


if __name__ == '__main__':
    unittest.main()
