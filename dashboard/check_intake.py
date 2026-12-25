"""Browser acceptance for the public multi-candidate intake (fictional candidates; no model runs).

On an iPhone 13 screen: the public form fills itself from a Word resume, takes the rest, and returns a private link;
the candidate's status page (the dashboard's own list and review cards, signed in by the private key) shows the
queue, takes the answers to AI drafts, and offers corrections; the operator's Candidates page lists the candidate.
"""
import io
import json
import re
import sys
import tempfile
import threading
import zipfile
from contextlib import closing
from unittest.mock import patch
from pathlib import Path
from urllib.parse import unquote
from xml.sax.saxutils import escape

from playwright.sync_api import expect, sync_playwright

from resume_dashboard import DashboardServer, Workspace, handler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

TEXT = """Kiran Example
kiran.example@example.com | +91 90000 77777
Skills: Java, Spring Boot, MySQL, Docker
EMPLOYMENT HISTORY
Company / employer
Employment dates
Example Health Services Pvt Ltd
11 Jul 2022 – 08 Apr 2025
Demo Software Pvt Ltd
23 Aug 2021 – 22 Apr 2022
EDUCATION
Highest Qualification
B.Tech
College / University
Example College, Bengaluru
Education Passing Year
2015
"""
# The AI reading of the upload (the import queue) is a stand-in: the real one is the Ollama that serves production on
# this PC, and when its reading landed decided whether this check passed there (never on CI, which has no Ollama). This
# is what a model reads from TEXT: the same two employers without job titles (TEXT states none), the college without
# its city. It is held until the candidate has typed the job titles, the moment that once added both jobs again.
AI_READING = {
    'full_name': 'Kiran Example', 'email': 'kiran.example@example.com', 'phone': '+91 90000 77777',
    'skills': ['Java', 'Spring Boot', 'MySQL', 'Docker'],
    'experience': [{'company': 'Example Health Services Pvt Ltd', 'position': '', 'start': '11 Jul 2022',
                    'end': '08 Apr 2025'},
                   {'company': 'Demo Software Pvt Ltd', 'position': '', 'start': '23 Aug 2021', 'end': '22 Apr 2022'}],
    'education': [{'degree': 'B.Tech', 'institution': 'Example College', 'location': 'Bengaluru', 'end': '2015'}],
}


def png(width=60, height=80):
    """A small solid-colour PNG: the fictional candidate's passport photo."""
    import struct
    import zlib
    rows = b''.join(b'\x00' + b'\x9c\xb4\xd8' * width for _ in range(height))
    chunk = lambda kind, data: (struct.pack('>I', len(data)) + kind + data  # noqa: E731
                                + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def docx(text):
    body = ''.join(f'<w:p><w:r><w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>' for line in text.splitlines())
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/'
                         f'2006/main"><w:body>{body}</w:body></w:document>')
    return data.getvalue()


def no_sideways_scroll(page):
    width = page.evaluate('document.documentElement.scrollWidth')
    assert width <= page.viewport_size['width'], (width, page.viewport_size)


def blank_application(page):
    expect(page.get_by_role('button', name='Start New Application')).to_be_visible()
    expect(page.locator('#ap-form')).to_have_attribute('autocomplete', 'off')
    expect(page.locator('[data-field="full_name"]')).to_have_attribute('autocomplete', 'off')
    expect(page.locator('[data-field="email"]')).to_have_attribute('autocomplete', 'off')
    expect(page.locator('[data-field="phone"]')).to_have_attribute('autocomplete', 'off')
    expect(page.locator('#ap-photo-status')).to_be_empty()
    expect(page.locator('#ap-form')).to_be_visible()
    assert page.evaluate('''() => [...document.querySelectorAll('#ap-form input, #ap-form textarea, #ap-form select, #ap-file')]
        .every(field => field.type === 'checkbox' ? !field.checked : field.value === '')''')


def check_previous_visit(browser, origin):
    page = browser.new_page()
    try:
        draft = {'full_name': 'Previous Fictional Applicant', 'phone': '+44 7700 900901',
                 'email': 'previous@example.test', 'photo': 'data:image/jpeg;base64,AA==', 'dob': '1994-12-18'}
        old_key = 'A' * 43
        saved = {'resumeops-apply-draft': draft,
                 'resumeops-apply-pending': {'key': old_key, 'form': draft},
                 'resumeops-apply-session': 'B' * 32,
                 'resumeops-applications': [{'c': 'RO-OLD0000000', 'k': old_key, 'name': draft['full_name']}]}
        page.add_init_script('''(() => {
            if (sessionStorage.getItem('seeded')) return;
            const saved = ''' + json.dumps(saved) + ''';
            for (const [key, data] of Object.entries(saved)) localStorage.setItem(key, JSON.stringify(data));
            sessionStorage.setItem('seeded', 'yes');
        })()''')
        attempts = []
        page.route('**/apply/api/submit', lambda route: (attempts.append(route.request.post_data_json), route.abort()))
        page.goto(origin + '/apply')
        blank_application(page)
        expect(page.get_by_text(draft['full_name'])).to_have_count(0)
        expect(page.locator('a[href*="RO-OLD0000000"]')).to_have_count(0)
        page.get_by_role('button', name='Resume Saved Draft').click()
        expect(page.locator('[data-field="full_name"]')).to_have_value(draft['full_name'])
        expect(page.locator('[data-field="photo"]')).to_have_value(draft['photo'])
        assert page.evaluate("JSON.parse(localStorage.getItem('resumeops-apply-draft')).key") == old_key
        page.get_by_role('button', name='Start New Application').click()
        blank_application(page)
        expect(page.get_by_role('button', name='Resume Saved Draft')).to_be_visible()
        assert not attempts, 'a saved or interrupted application requires a fresh submit action'

        pending_reads = []

        def hold_or_import(route):
            if pending_reads:
                route.fulfill(json={'candidate': {'full_name': 'Next Fictional Applicant'}, 'ai': None})
            else:
                pending_reads.append(route)

        page.route('**/apply/api/prefill', hold_or_import)
        with page.expect_request('**/apply/api/prefill'):
            page.set_input_files('#ap-file', files=[{'name': 'previous.docx', 'buffer': docx(TEXT),
                                                     'mimeType': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}])
        page.get_by_role('button', name='Start New Application').click()
        pending_reads[0].fulfill(json={'candidate': draft, 'ai': None})
        page.set_input_files('#ap-file', files=[{'name': 'next.docx', 'buffer': docx(TEXT),
                                                 'mimeType': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}])
        expect(page.locator('[data-field="full_name"]')).to_have_value('Next Fictional Applicant')
        expect(page.locator('[data-field="photo"]')).to_have_value('')
        page.get_by_role('button', name='Start New Application').click()
        blank_application(page)
        assert page.evaluate("JSON.parse(localStorage.getItem('resumeops-apply-draft')).key") != old_key
        assert page.evaluate("JSON.parse(localStorage.getItem('resumeops-applications'))[0].k") == old_key
    finally:
        page.close()


def check_input(operator, candidate, status):
    """Preview Input and Download Input on the candidate's row: what they submitted, exactly as submitted (no AI
    drafts), as a page in a new tab and as Kiran_Example_Java_Backend_Developer_Input.pdf, at this status."""
    row = operator.locator(f'#cand-{candidate}')
    expect(row).to_contain_text(status, timeout=15000)
    preview = row.get_by_role('link', name='Preview Input')
    expect(preview).to_be_visible()
    assert preview.get_attribute('target') == '_blank', 'opens beside the Candidates page'
    with operator.context.expect_page() as opened:
        preview.click()
    page = opened.value
    page.wait_for_load_state()
    text = page.locator('body').inner_text()
    for value in ('Kiran Example', 'Java Backend Developer', 'Associate Engineer', 'Demo Software Pvt Ltd',
                  'Built Spring Boot REST APIs for appointment booking with Java and MySQL.', 'Clinic Booking API',
                  '2015', '1996-04-12', 'Bengaluru, Pune', '7.5 LPA', 'Fixed + variable', 'kiran.naukri@example.com',
                  candidate, 'no AI-generated or AI-modified content'):
        assert value in text, (status, value)
    for heading in ('Personal details', 'Recruiter details', 'Target role', 'Skills', 'Work experience', 'Education',
                    'Projects'):
        expect(page.get_by_role('heading', name=heading, exact=True)).to_be_visible()
    photo = page.locator('img.photo')
    page.wait_for_function('img => img.complete && img.naturalWidth > 0', arg=photo.element_handle())
    no_sideways_scroll(page)
    page.close()
    with operator.expect_download() as download:
        row.get_by_role('button', name='Download Input').click()
    assert download.value.suggested_filename == 'Kiran_Example_Java_Backend_Developer_Input.pdf', (
        download.value.suggested_filename)
    data = Path(download.value.path()).read_bytes()
    assert data.startswith(b'%PDF-') and len(data) > 5000, len(data)
    expect(operator.locator('#cd-message')).not_to_contain_text('unavailable')


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        workspace = Workspace(Path(temp), code_root=ROOT)
        server = DashboardServer(('127.0.0.1', 0), handler(workspace, '', 'token'))
        origin = f'http://127.0.0.1:{server.server_port}'
        server.RequestHandlerClass = handler(workspace, origin, 'token')
        (workspace.root / '.resumeops-queue-paused').write_text('{}', encoding='utf-8')  # saved, not prepared
        reading = threading.Event()

        def ai_reading(extension, data, report):
            report('Extracting candidate details with Ollama')
            reading.wait(60)
            return {'profile': AI_READING, 'source': TEXT}
        workspace.draft = ai_reading
        # server_close must drain outstanding browser requests before Python closes stderr.
        server.daemon_threads = False
        server.block_on_close = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        database = workspace.root / '.resumeops-automation.sqlite3'
        # Daybreak (a local stand-in with real worker keys) and the operator's approval of its computers' keys.
        from daybreak_bridge import DaybreakBridge, worker_fingerprint
        from fake_daybreak import FakeDaybreak
        import sqlite3

        def connection():
            db = sqlite3.connect(database)
            db.row_factory = sqlite3.Row
            return db
        bridge = DaybreakBridge(workspace.root, connection)
        daybreak = FakeDaybreak(bridge.public_key())
        (workspace.root / '.resumeops-daybreak.json').write_text(json.dumps({'url': daybreak.url}), encoding='utf-8')
        for worker in daybreak.workers:
            bridge.approve(worker.key_id, worker_fingerprint(worker.jwk), worker.id, worker.name)
        no_cache = patch('daybreak_bridge.STATUS_CACHE_SECONDS', 0)
        no_cache.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                check_previous_visit(browser, origin)
                phone = browser.new_context(**playwright.devices['iPhone 13'])
                page = phone.new_page()
                page.goto(origin + '/apply')
                no_sideways_scroll(page)
                page.set_input_files('#ap-file', files=[{
                    'name': 'kiran.docx', 'buffer': docx(TEXT),
                    'mimeType': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}])
                field = lambda path: page.locator(f'[data-field="{path}"]')  # noqa: E731
                expect(field('full_name')).to_have_value('Kiran Example', timeout=20000)
                expect(field('email')).to_have_value('kiran.example@example.com')
                expect(field('phone')).to_have_value('+91 90000 77777')
                expect(field('work_experience.0.company')).to_have_value('Example Health Services Pvt Ltd')
                expect(field('work_experience.1.start')).to_have_value('23 Aug 2021')
                expect(field('education.0.graduation_year')).to_have_value('2015')
                assert 'Spring Boot' in field('skills').input_value()
                # A missing mandatory fact is shown at its field, not after a round trip.
                page.locator('#ap-consent').check()
                page.locator('#ap-submit').click()
                expect(page.locator('#ap-error')).to_contain_text('city')
                field('location').fill('Pune')
                field('role').fill('Java Backend Developer')
                for index, title in ((0, 'Software Engineer'), (1, 'Associate Engineer')):
                    field(f'work_experience.{index}.position').fill(title)
                    field(f'work_experience.{index}.responsibilities').fill(
                        'Built Spring Boot REST APIs for appointment booking with Java and MySQL.')
                field('education.0.degree').fill('B.Tech')
                # The AI reading lands after the candidate typed: it completes the entries the form has and never adds
                # them again (an untitled third job once blocked the application: "Job 3: enter job title").
                expect(page.locator('#ap-prefill')).to_contain_text('AI')
                reading.set()
                expect(page.locator('#ap-prefill')).to_have_text('Import complete. Review before submitting.',
                                                                  timeout=20000)
                expect(page.locator('[data-list="work_experience"] > fieldset')).to_have_count(2)
                expect(page.locator('[data-list="education"] > fieldset')).to_have_count(1)
                expect(field('work_experience.0.position')).to_have_value('Software Engineer')
                expect(field('work_experience.1.position')).to_have_value('Associate Engineer')
                expect(field('education.0.university')).to_have_value('Example College, Bengaluru')
                # Details for recruiters (never on the resume): all mandatory; the photo is scaled in the browser.
                page.locator('#ap-consent').check()
                page.locator('#ap-submit').click()
                expect(page.locator('#ap-error')).to_contain_text('date of birth')
                field('dob').fill('1996-04-12')
                field('preferred_location').fill('Bengaluru, Pune')
                field('current_salary').fill('7.5 LPA')
                field('salary_type').select_option('Fixed + variable')
                page.locator('#ap-submit').click()
                expect(page.locator('#ap-error')).to_contain_text('passport size photo')
                page.set_input_files('#ap-photo', files=[{'name': 'photo.png', 'mimeType': 'image/png', 'buffer': png()}])
                expect(page.locator('#ap-photo-status')).to_contain_text('Photo added')
                # Specialization and CGPA / percentage are mandatory (marked *); skills and projects are optional.
                for path in ('education.0.specialization', 'education.0.cgpa'):
                    expect(page.locator(f'label:has([data-field="{path}"]) .ap-req')).to_have_count(1)
                expect(page.locator('#ap-skills-title .ap-req')).to_have_count(0)
                expect(page.locator('#ap-projects-title .ap-opt')).to_have_text('(optional)')
                expect(page.locator('label:has([data-field="work_experience.0.responsibilities"]) .ap-req')).to_have_count(0)
                field('education.0.specialization').fill('')
                page.locator('#ap-submit').click()
                expect(page.locator('#ap-error')).to_contain_text('specialization')
                field('education.0.specialization').fill('Mechanical Engineering')
                field('education.0.cgpa').fill('8.1')
                field('projects.0.name').fill('Clinic Booking API')
                field('projects.0.stack').fill('Java, Spring Boot, MySQL')
                field('projects.0.description').fill('Built booking endpoints with Spring Boot and MySQL.')

                # Naukri headline refresh: the login goes to Daybreak like a Data Room account. The browser seals the
                # password for Daybreak's two computers; their own keys open it. A refused password is shown, and the
                # form is not sent until the login is verified (or the option is unticked).
                expect(page.locator('#ap-naukri')).to_be_visible()
                expect(page.locator('#ap-naukri-fields')).to_be_hidden()
                page.locator('#ap-naukri-on').check()
                field('naukri_email').fill('Kiran.Naukri@example.com')
                secret = page.locator('#ap-naukri-password')
                secret.fill('Wrong#Pass')
                page.locator('#ap-naukri-verify').click()
                expect(page.locator('#ap-error')).to_contain_text('Allow ResumeOps')
                page.locator('#ap-naukri-consent').check()
                page.locator('#ap-naukri-verify').click()
                status = page.locator('#ap-naukri-status')
                expect(status).to_contain_text('Waiting for its computers', timeout=20000)
                expect(secret).to_have_value('')  # nothing keeps the typed password
                profile = next(iter(daybreak.roster))
                assert sorted(daybreak.opened) == [(profile, 'Jagadeesh', 'Wrong#Pass'),
                                                   (profile, 'RTX 4060', 'Wrong#Pass')], daybreak.opened
                daybreak.collect(profile)
                expect(status).to_contain_text('Signing in to Naukri', timeout=15000)
                daybreak.sign_in(profile, 'attention', 'login')
                expect(status).to_contain_text('did not accept this password', timeout=15000)
                page.locator('#ap-consent').check()
                page.locator('#ap-submit').click()
                expect(page.locator('#ap-error')).to_contain_text('Verify your Naukri login')
                secret.fill('Naukri#Pass1')
                page.locator('#ap-naukri-verify').click()
                expect(status).to_contain_text('Waiting for its computers', timeout=20000)
                assert daybreak.opened[-1] == (profile, 'Jagadeesh', 'Naukri#Pass1') or \
                    daybreak.opened[-1] == (profile, 'RTX 4060', 'Naukri#Pass1'), daybreak.opened
                assert len(daybreak.roster) == 1, 'the corrected password goes to the same Daybreak candidate'
                daybreak.collect(profile)
                daybreak.sign_in(profile)
                expect(status).to_contain_text('Naukri login verified', timeout=20000)
                assert daybreak.roster[profile]['email'] == 'kiran.naukri@example.com'
                assert daybreak.roster[profile]['name'] == 'Kiran Example'
                page.wait_for_timeout(500)  # the draft is saved 300 ms after a change
                kept = page.evaluate('JSON.stringify(Object.assign({}, localStorage))')
                assert 'Naukri#Pass1' not in kept and 'Wrong#Pass' not in kept, 'no password in the saved draft'
                page.reload()
                blank_application(page)
                page.get_by_role('button', name='Resume Saved Draft').click()
                expect(field('projects.0.name')).to_have_value('Clinic Booking API')
                expect(page.locator('#ap-photo-status')).to_contain_text('Photo added')  # the photo is in the draft
                expect(field('naukri_email')).to_have_value('kiran.naukri@example.com')
                expect(page.locator('#ap-naukri-on')).to_be_checked()
                page.locator('#ap-consent').check()
                page.locator('#ap-submit').click()
                expect(page.locator('#ap-done')).to_be_visible(timeout=20000)
                expect(page.locator('#ap-form')).to_be_hidden()  # seen live: the form stayed under the receipt
                link = page.locator('#ap-done-link').input_value()
                assert '/apply/status#c=RO-' in link and '&k=' in link, link
                candidate = link.split('#c=')[1].split('&')[0]
                no_sideways_scroll(page)

                # The candidate's own page: the application waits for the operator.
                page.goto(link)
                expect(page.locator('#st-who')).to_contain_text(candidate)
                expect(page.locator('#st-who')).to_contain_text('Kiran Example')
                expect(page.locator('#st-state')).to_contain_text('Received', timeout=15000)
                assert page.locator('#st-files').is_hidden()
                no_sideways_scroll(page)
                with closing(__import__('sqlite3').connect(database)) as db:
                    assert db.execute('SELECT count(*) FROM automation').fetchone()[0] == 0, 'nothing runs before Start'

                # The operator's page: every detail the candidate entered, and Start processing (the local origin
                # is the operator).
                operator = browser.new_page(viewport={'width': 1366, 'height': 900})
                operator.on('dialog', lambda dialog: dialog.accept())
                # Candidates sits beside My Resumes, with the number of applications not started yet, on a desktop
                # and on a phone (a full-width tab bar there).
                operator.goto(origin + '/')
                expect(operator.locator('#auto-candidates-link')).to_be_visible(timeout=15000)
                expect(operator.locator('#auto-candidates-badge')).to_have_text('1')
                handset = browser.new_context(**playwright.devices['iPhone 13']).new_page()
                handset.goto(origin + '/')
                expect(handset.locator('#auto-candidates-link')).to_be_visible(timeout=15000)
                expect(handset.locator('#auto-candidates-badge')).to_have_text('1')
                box = handset.locator('#auto-candidates-link').bounding_box()
                assert box and box['height'] >= 44 and box['x'] + box['width'] <= 390, box  # a whole, tappable tab
                no_sideways_scroll(handset)
                handset.goto(origin + '/candidates')
                expect(handset.locator('#cd-rows')).to_contain_text('Kiran Example', timeout=15000)
                start_box = handset.get_by_role('button', name='Start processing').bounding_box()
                assert start_box and start_box['height'] >= 44, start_box
                # Share via WhatsApp: visible on a phone, a whole-width touch target.
                share = handset.get_by_role('link', name='Share via WhatsApp')
                expect(share).to_be_visible()
                share_box = share.bounding_box()
                assert share_box and share_box['height'] >= 44 and share_box['width'] >= 300, share_box
                no_sideways_scroll(handset)
                operator.goto(origin + '/candidates')
                expect(operator.locator('#cd-rows')).to_contain_text(candidate, timeout=15000)
                expect(operator.locator('#cd-rows')).to_contain_text('Kiran Example')
                expect(operator.locator('#cd-rows')).to_contain_text('Not started')
                assert operator.locator('#cd-form-url').input_value() == origin + '/apply'
                # ...and on a computer: one tap opens WhatsApp with a prefilled invitation holding the public form link.
                share = operator.get_by_role('link', name='Share via WhatsApp')
                expect(share).to_be_visible()
                href = share.get_attribute('href')
                assert href.startswith('https://wa.me/?text='), href
                invitation = unquote(href.split('?text=', 1)[1])
                assert origin + '/apply' in invitation and 'no login' in invitation, invitation
                assert share.get_attribute('target') == '_blank', 'opens WhatsApp beside the dashboard'
                operator.get_by_role('button', name='Details').click()
                details = operator.locator('.cd-details')
                expect(details).to_contain_text('Associate Engineer at Demo Software Pvt Ltd')
                expect(details).to_contain_text('Built Spring Boot REST APIs for appointment booking with Java and MySQL.')
                expect(details).to_contain_text('Clinic Booking API')
                expect(details).to_contain_text('Year of completion: 2015')
                expect(details).to_contain_text('Pune')
                recruiter = details.locator('section', has=operator.get_by_role('heading', name='Recruiter details'))
                for term, value in (('Date of birth', '1996-04-12'), ('Preferred location', 'Bengaluru, Pune'),
                                    ('Current salary', '7.5 LPA'), ('Salary type', 'Fixed + variable')):
                    expect(recruiter).to_contain_text(term + value)
                naukri_box = details.locator('section', has=operator.get_by_role('heading', name='Naukri (Daybreak)'))
                expect(naukri_box).to_contain_text('Naukri login emailkiran.naukri@example.com')
                expect(naukri_box).to_contain_text('Daybreak candidate' + profile)
                with closing(__import__('sqlite3').connect(database)) as db:
                    saved = db.execute('SELECT form FROM intake WHERE candidate=?', (candidate,)).fetchone()[0]
                assert 'Pass1' not in saved and 'password' not in saved.lower(), 'no password stored with the application'
                photo = details.locator('.cand-photo img')
                expect(photo).to_be_visible()
                operator.wait_for_function('img => img.complete && img.naturalWidth > 0', arg=photo.element_handle())
                check_input(operator, candidate, 'Not started')
                operator.get_by_role('button', name='Start processing').click()
                expect(operator.locator('#cd-message')).to_contain_text('Processing started', timeout=15000)
                operator.wait_for_timeout(6000)  # past a list refresh (every 5 s): seen in CI, it erased the message
                expect(operator.locator('#cd-message')).to_contain_text('Processing started')
                expect(operator.locator('#cd-rows')).to_contain_text('Waiting in queue', timeout=15000)
                with closing(__import__('sqlite3').connect(database)) as db:
                    owner, identifier, payload, label = db.execute(
                        'SELECT owner, id, payload, candidate FROM automation').fetchone()
                request = json.loads(payload)
                # The operator's own resume workflow on the details as typed: the project keeps its name, technologies
                # and description, and the education its year (as the operator's resume, labelled with the name).
                from resume_bot.generate import split_project
                profile = request['profile']
                assert label == 'Kiran Example', label
                assert [split_project(p)[0] for p in profile['projects']] == ['Clinic Booking API'], profile['projects']
                assert split_project(profile['projects'][0])[1] == ['Java', 'Spring Boot', 'MySQL'], profile['projects']
                assert [e['end'] for e in profile['education']] == ['2015'], profile['education']
                assert owner != __import__('intake').candidate_owner(candidate), 'an operator resume, not the candidate'

                # Records link both ways. My Resumes names the application; its link opens that candidate's details.
                operator.goto(origin + '/')
                expect(operator.locator('#auto-candidates-badge')).to_be_hidden(timeout=15000)  # none waiting now
                chip = operator.locator(f'li[data-id="{identifier}"] .auto-application')
                expect(chip).to_have_text(f'Application {candidate}', timeout=15000)
                chip.click()
                operator.wait_for_url(f'**/candidates#{candidate}')
                expect(operator.locator(f'#cand-{candidate}')).to_be_visible(timeout=15000)
                expect(operator.locator('.cd-details')).to_contain_text('Associate Engineer at Demo Software Pvt Ltd')
                # Waiting for review: "Review in My Resumes" opens exactly that resume.
                with closing(__import__('sqlite3').connect(database)) as db, db:
                    db.execute("UPDATE automation SET status='needs_input', stage='Review AI drafts' WHERE id=?",
                               (identifier,))
                operator.reload()
                review = operator.get_by_role('link', name='Review in My Resumes')
                expect(review).to_have_attribute('href', f'/#resume-{identifier}', timeout=15000)
                review.click()
                expect(operator.locator(f'li[data-id="{identifier}"].auto-focus')).to_be_visible(timeout=15000)
                with closing(__import__('sqlite3').connect(database)) as db, db:
                    db.execute("UPDATE automation SET status='complete', stage='Verified resume ready' WHERE id=?",
                               (identifier,))
                operator.goto(origin + '/candidates')
                # A finished resume can be prepared again from the same details (the operator's choice): a new version,
                # its own resume linked to the application; the first one stays.
                operator.get_by_role('button', name='Process again').click(timeout=15000)
                expect(operator.locator('#cd-message')).to_contain_text('Processing started', timeout=15000)
                with closing(__import__('sqlite3').connect(database)) as db:
                    runs = db.execute('SELECT job_id FROM intake_runs WHERE candidate=? ORDER BY started',
                                      (candidate,)).fetchall()
                    statuses = dict(db.execute('SELECT id, status FROM automation').fetchall())
                assert len(runs) == 2 and runs[0][0] == identifier and runs[1][0] != identifier, runs
                assert statuses[identifier] == 'complete' and statuses[runs[1][0]] == 'queued', statuses
                operator.reload()
                check_input(operator, candidate, 'Waiting in queue')

                # The candidate follows it, and downloads the finished resume; nothing else.
                page.reload()
                expect(page.locator('#st-state')).to_contain_text('Queued for preparation', timeout=15000)
                folder = workspace.private_output / f'private-{owner}' / 'rev1'
                folder.mkdir(parents=True)
                (folder / 'resume.pdf').write_bytes(b'%PDF-1.4 fictional resume')
                (folder / 'result.json').write_text(json.dumps({'candidate': 'Kiran Example', 'ats': {
                    'role': 'java-backend-developer', 'template': 'standard'}}), encoding='utf-8')
                revision = f'private-{owner}/rev1'
                with patch('intake.IntakeDesk.candidate_jobs', lambda desk, who: [
                        {'id': identifier, 'status': 'complete', 'percent': 100, 'stage': 'Verified resume ready',
                         'revision': revision, 'ats': 97}] if who == candidate else []):
                    page.reload()
                    expect(page.locator('#st-state')).to_contain_text('Your resume is ready', timeout=15000)
                    with page.expect_download() as download:
                        page.locator('#st-pdf').click()
                    # Named as on the operator's pages: Candidate_Name_Designation_vN.pdf.
                    assert download.value.suggested_filename == 'Kiran_Example_Java_Backend_Developer_v1.pdf', (
                        download.value.suggested_filename)
                    assert Path(download.value.path()).read_bytes() == b'%PDF-1.4 fictional resume'
                no_sideways_scroll(page)

                # Corrections: the form opens with the candidate's facts and saves a new version; the operator sees
                # that the details changed after processing started.
                page.get_by_role('link', name='Correct my details').click()
                expect(field('location')).to_have_value('Pune', timeout=15000)
                expect(page.locator('#ap-photo-status')).to_contain_text('Your photo is on file')
                expect(page.locator('[data-field="photo"]')).to_have_value('')
                expect(page.get_by_role('button', name='Resume Saved Draft')).to_be_hidden()
                expect(page.locator('#ap-naukri-status')).to_contain_text('connected to Daybreak')  # kept as it is
                field('location').fill('Mumbai')
                page.locator('#ap-consent').check()
                page.locator('#ap-submit').click()
                expect(page.locator('#ap-done-id')).to_contain_text('corrected details saved', timeout=20000)
                page.goto(origin + '/apply')
                blank_application(page)
                expect(page.get_by_text('Kiran Example', exact=False)).to_have_count(0)
                expect(page.get_by_role('button', name='Resume Saved Draft')).to_be_hidden()
                operator.reload()
                expect(operator.get_by_role('button', name='Start again with new details')).to_be_visible(timeout=15000)
                browser.close()
        finally:
            no_cache.stop()
            daybreak.close()
            server.shutdown()
            server.RequestHandlerClass.stop_imports()
            server.server_close()
    print('Intake browser acceptance passed: blank new form, draft opt-in, late import isolation, Word prefill, '
          'private link, nothing processed '
          'before Start, Candidates beside My Resumes with its badge (desktop and phone), Share via WhatsApp with the form link, full details, Preview Input and Download Input (the input as submitted, Candidate_Name_Designation_Input.pdf) before and after processing starts, Start processing '
          'and Process again (a new linked version of the typed details), resume and application linked both ways, the candidate '
          'progress and PDF download, corrections flagged for the operator, and the Naukri login sealed in the browser for '
          'Daybreak\'s computers with the sign-in outcome shown and no password kept.')


if __name__ == '__main__':
    main()
