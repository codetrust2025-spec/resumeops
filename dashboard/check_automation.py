"""Browser and HTTP acceptance for one-submit automation with an isolated watcher."""
import json
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
from xml.sax.saxutils import escape
from zipfile import ZipFile
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from resume_dashboard import Workspace, handler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from resume_bot.automation import CONSENT_VERSION, source_profile, tailor_facts, verified_automation, verified_request
from resume_bot.ollama import OllamaError
from resume_bot.pipeline import CODE, scan
from resume_bot.compile import compile_latex
from resume_bot.storage import write_json

PUBLIC = 'https://resumeops.example'
TARGET = 'Azure Data Engineer'
SOURCE = """Synthetic Applicant
synthetic@example.test | +44 7700 900123
Experience
Example Studio
UI Developer
January 2022 - December 2024
Built reporting interfaces using SQL queries.
Education
Example University
BSc Computing
Skills
SQL, JavaScript
Projects
Reporting dashboard
Certifications
Cloud Practitioner (planned)
"""


def make_facts():
    return {'full_name': 'Synthetic Applicant', 'email': 'synthetic@example.test', 'phone': '+44 7700 900123',
            'skills': ['SQL', 'JavaScript'],
            'experience': [{'company': 'Example Studio', 'position': 'UI Developer',
                            'start': 'January 2022', 'end': 'December 2024',
                            'bullets': ['Built reporting interfaces using SQL queries.']}],
            'education': [{'institution': 'Example University', 'degree': 'BSc Computing'}],
            'projects': ['Reporting dashboard'],
            'certifications': ['Cloud Practitioner (planned)']}


def evidence_model(*args, **kwargs):
    if 'Rank the evidence' in args[1]:
        # Deliberately include made-up prose and maliciously shaped ranks.
        return {'skills': [1, 1, 0, 'Azure'], 'projects': ['Fabricated project'],
                'work_0': [0, 'Migrated 100 TB to Azure']}
    return make_facts()


class AccessFixture:
    def claims(self, token):
        return {'email': token + '@example.test'} if token in {'alice', 'bob'} else None

    def accepts(self, token):
        return bool(self.claims(token))


class AutomationContract(unittest.TestCase):
    def test_target_changes_only_objective_and_order(self):
        from resume_bot.automation import role_intelligence
        for previous, target in (('Retail Associate', 'Software Engineer'),
                                 ('QA Analyst', 'Full Stack Developer'), ('UI Developer', TARGET)):
            with self.subTest(target=target):
                facts = make_facts()
                facts['experience'][0]['position'] = previous
                intelligence = role_intelligence(target)
                with patch('resume_bot.automation.generate', side_effect=evidence_model):
                    profile = tailor_facts(facts, intelligence['label'], 3, intelligence, object())
                self.assertEqual(profile['experience'][0]['position'], previous)
                self.assertIn(target, profile['headline'])
                self.assertNotIn('100 TB', json.dumps(profile))
                packet, _ = verified_request(profile, target, 3, intelligence)
                owner, identifier = 'a' * 64, 'b' * 64
                packet['target'].update(automation_owner=owner, automation_id=identifier)
                proof = {'automation': {'facts': facts, 'consent': CONSENT_VERSION,
                                         'submission_sha256': identifier},
                         'operation': identifier, 'approved_by': owner}
                self.assertTrue(verified_automation(packet['profile'], packet['target'], proof))
                packet['profile']['skills'].append(target)
                self.assertFalse(verified_automation(packet['profile'], packet['target'], proof))

    def test_role_objective_does_not_count_as_ats_evidence(self):
        from resume_bot.profile import validate_profile
        from resume_bot.workflow import analyze

        profile = validate_profile(make_facts())
        profile['headline'] = 'Target role: Azure Data Engineer'
        target = {'role': 'custom', 'role_title': 'Azure Data Engineer', 'template': 'standard',
                  'automation_owner': 'a' * 64, 'experience_years': 3}
        score = analyze(profile, target, ['Azure', 'SQL'])
        self.assertEqual(score['matched'], ['SQL'])
        self.assertEqual(score['missing'], ['Azure'])

    def test_document_sources_exclude_planned_certificates(self):
        with patch('resume_bot.automation.extract_profile', return_value=make_facts()):
            profile = source_profile(SOURCE, object())
        self.assertEqual(profile['certifications'], [])
        self.assertEqual(profile['projects'], ['Reporting dashboard'])
        self.assertEqual(profile['skills'], ['SQL', 'JavaScript'])

    def test_retry_keeps_source_checkpoint_and_receipt(self):
        import base64
        from contextlib import closing
        from automation_jobs import AutomationJobs

        with tempfile.TemporaryDirectory() as temp:
            workspace = Workspace(Path(temp), code_root=ROOT)
            jobs = AutomationJobs(workspace)
            payload = {'role': TARGET, 'consent': CONSENT_VERSION, 'extension': 'txt',
                       'document': base64.b64encode(SOURCE.encode()).decode()}
            with patch.object(jobs, 'start'):
                job_id = jobs.enqueue('a' * 64, payload)
                self.assertEqual(jobs.enqueue('a' * 64, payload), job_id)
            # This contract is about retries keeping completed work. The role rules (a UI Developer has none of Azure
            # Data Engineer's own stack, and JavaScript is not shown for it) are covered by tests/test_role_control.py,
            # so they are left out here and the job reaches the ranking step this contract interrupts.
            with patch.object(workspace, 'read_automation_source', return_value=SOURCE) as reader, \
                    patch('resume_bot.automation.extract_profile', return_value=make_facts()), \
                    patch('resume_bot.generate.lacks_role_core', return_value=False), \
                    patch('resume_bot.generate.catalog_skill_suggestions', return_value=[]), \
                    patch('resume_bot.generate.fits_role', return_value=True), \
                    patch('resume_bot.generate.technical_job', return_value=False), \
                    patch('resume_bot.generate.generate', return_value={}), \
                    patch('resume_bot.automation.generate', side_effect=[OllamaError('transient'), {}]):
                # Every model call is stubbed (drafts and project suggestions answer nothing): a check never reaches the
                # real Ollama on the shared GPU.
                with closing(jobs.connection()) as db:
                    job = db.execute('SELECT * FROM automation').fetchone()
                jobs._prepare(job)
                review = jobs.list('a' * 64)[0]
                self.assertEqual([q['id'] for q in review['questions']], ['projects.0.details'])
                self.assertEqual(review['proposals'], [])
                with patch.object(jobs, 'start'):
                    jobs.answer('a' * 64, job_id, {'projects.0.details': ''})
                with closing(jobs.connection()) as db:
                    job = db.execute('SELECT * FROM automation').fetchone()
                jobs._prepare(job)
                with closing(jobs.connection()) as db:
                    retry = db.execute('SELECT * FROM automation').fetchone()
                self.assertEqual(retry['status'], 'retrying')
                self.assertEqual(retry['attempts'], 1)
                self.assertGreater(retry['next_retry'], time.time())
                self.assertEqual(reader.call_count, 1)
                failed = json.loads(retry['execution'])[-1]
                self.assertEqual((failed['key'], failed['status']), ('ranking', 'retrying'))
                self.assertIsNotNone(failed['ended'])
                jobs._prepare(retry)
                self.assertEqual(reader.call_count, 1)
            with closing(jobs.connection()) as db:
                final = db.execute('SELECT * FROM automation').fetchone()
            self.assertEqual(final['status'], 'handed_off')
            self.assertIsNone(final['payload'])
            ranking = [event for event in json.loads(final['execution']) if event['key'] == 'ranking']
            self.assertEqual([event['status'] for event in ranking], ['retrying', 'completed'])
            self.assertEqual(ranking[-1]['retries'], 1)
            self.assertEqual(len(list(workspace.private_inbox.glob('private-*.json'))), 1)

    def test_cross_employer_title_is_confirmed_never_assumed(self):
        from resume_bot.automation import NeedsInput, apply_answers
        facts = make_facts()
        facts['experience'][0]['position'] = 'Principal Engineer'
        with patch('resume_bot.automation.extract_profile', return_value=facts):
            with self.assertRaises(NeedsInput) as caught:
                source_profile(SOURCE, object())
        gap = caught.exception
        self.assertEqual([(q['id'], q['value']) for q in gap.questions],
                         [('experience.0.company', 'Example Studio'), ('experience.0.position', 'Principal Engineer')])
        self.assertIn('different places', gap.questions[0]['explanation'])
        profile = apply_answers(gap.draft, gap.questions, {'experience.0.company': 'Example Studio',
                                                           'experience.0.position': 'UI Developer'})
        self.assertEqual(profile['experience'][0]['position'], 'UI Developer')
        self.assertNotIn('Principal Engineer', json.dumps(profile))


def staging_documents(root):
    folder = root / 'fixtures'
    folder.mkdir()
    text, docx = folder / 'resume.txt', folder / 'resume.docx'
    text.write_text(SOURCE, encoding='utf-8')
    with ZipFile(docx, 'w') as archive:
        archive.writestr('word/document.xml',
                         '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                         '<w:body>' + ''.join('<w:p><w:r><w:t>' + escape(line) + '</w:t></w:r></w:p>'
                                              for line in SOURCE.splitlines()) + '</w:body></w:document>')
    (folder / 'main.tex').write_text(r'\documentclass{article}\begin{document}' + '\n' +
                                    '\n\n'.join(SOURCE.splitlines()) + r'\end{document}', encoding='utf-8')
    return text, docx, compile_latex(folder)


def fake_overleaf(zip_path, project_name, _profile, *, pdf_path, saved_url, on_step):
    shutil.copyfile(zip_path.parent / 'resume.pdf', pdf_path)
    return {'status': 'uploaded', 'url': 'https://www.overleaf.com/project/fixture', 'project_name': project_name}


def check():
    with tempfile.TemporaryDirectory() as temp:
        workspace = Workspace(Path(temp), code_root=ROOT)
        write_json(workspace.inbox / '.resume-bot-health.json', {'last_scan': time.time(), 'code': CODE})
        with ThreadingHTTPServer(('127.0.0.1', 0), handler(workspace, '', 'test')) as server:
            origin = f'http://127.0.0.1:{server.server_port}'
            server.RequestHandlerClass = handler(workspace, origin, 'test', web_origin=PUBLIC,
                                                 access_verifier=AccessFixture())
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with patch('resume_bot.automation.generate', side_effect=evidence_model),                         patch('resume_bot.generate.generate', side_effect=evidence_model), \
                        patch('resume_bot.automation.extract_profile', return_value=make_facts()), \
                        patch('resume_bot.certifications.recommended_certifications',
                              return_value=['Udemy: Example Stack - The Complete Guide (fictional)']), \
                        patch('resume_bot.pipeline.import_zip', side_effect=fake_overleaf), sync_playwright() as pw:
                    browser = pw.chromium.launch()
                    page = browser.new_page(**pw.devices['iPhone 13'])
                    page.goto(origin)
                    target = page.get_by_label('Target Role')
                    target.fill('Full Stack Developer')
                    # Upload Files holds only the files, Target Role, consent and Create Resume: no typed fields.
                    expect(page.locator('#auto-extra')).to_have_count(0)
                    expect(page.locator('#auto-manual')).to_be_hidden()
                    for name in ('Full name', 'Phone', 'Work or education facts (optional)', 'More details'):
                        expect(page.get_by_text(name, exact=True)).to_be_hidden()
                    expect(page.get_by_text('Choose Files')).to_be_visible()
                    upload = Path(temp) / 'extra-check.txt'
                    upload.write_text(SOURCE, encoding='utf-8')
                    page.locator('#auto-file').set_input_files(str(upload))
                    page.locator('#auto-consent').check()
                    sent = []

                    def refuse(route):
                        sent.append(route.request.post_data_json)
                        route.fulfill(status=400, content_type='application/json', body='{"error": "Checked."}')
                    page.route('**/api/automation', refuse)
                    page.get_by_role('button', name=re.compile(r'^(?:Create|Generate) Resume$')).click()
                    expect(page.get_by_text('Checked.')).to_be_visible()
                    page.unroute('**/api/automation')
                    assert len(sent) == 1 and len(sent[0]['documents']) == 1 and 'candidate' not in sent[0], sent
                    page.get_by_label('Enter Manually').check()
                    page.get_by_label('Full name').fill('Fresher Synthetic')
                    page.get_by_label('Phone', exact=True).fill('+44 7700 900456')
                    page.get_by_text('More details', exact=True).click()
                    page.get_by_label('Email (optional)').fill('fresher@example.test')
                    page.get_by_label('Years of experience (optional)').fill('0')
                    # Without confirmed skills the evidence gate would (rightly) ask for them first.
                    page.get_by_label('Technical skills (comma separated)').fill('SQL, JavaScript')
                    education = page.locator('details').filter(has=page.get_by_text('Education', exact=True))
                    education.locator('summary').click()
                    education.get_by_role('button', name='Add entry').click()
                    page.get_by_label('Institution').fill('Example University')
                    page.get_by_label('Degree', exact=True).fill('BSc')
                    page.locator('#auto-consent').check()
                    with page.expect_response(lambda response: response.url.endswith('/api/automation') and
                                              response.request.method == 'POST') as accepted:
                        page.get_by_role('button', name=re.compile(r'^(?:Create|Generate) Resume$')).click()
                    assert accepted.value.status == 202, accepted.value.text()
                    # SQL and JavaScript are none of Full Stack Developer's own stack: the role's skills are confirmed
                    # once (here the fake model suggests nothing, so the candidate's own skills are kept as listed).
                    page.locator('#auto-job-list').get_by_role('button', name='Needs your input', exact=True).click()
                    skills = page.get_by_label(re.compile(r'^Skills for Full Stack Developer'))
                    expect(skills).to_have_value('SQL, JavaScript')
                    # A ticked Udemy course asks for its title exactly as on the certificate (titles change with
                    # each edition); unticked, nothing is asked and nothing is printed.
                    card = skills.locator('xpath=ancestor::form')
                    course = card.get_by_role('checkbox', name=re.compile(r'Udemy: ')).first
                    title = card.get_by_label('Course title exactly as on your certificate').first
                    expect(title).to_be_hidden()
                    course.check()
                    expect(title).to_be_visible()
                    expect(title).to_have_value(re.compile(r'\S'))
                    course.uncheck()
                    expect(title).to_be_hidden()
                    card.get_by_role('button', name=re.compile('Continue')).click()
                    expect(page.locator('#auto-job-list')).to_contain_text('Waiting for the resume builder')  # in the card
                    auth = {'interrupted': False, 'renewed': False}

                    def expire_once(route):
                        if not auth['interrupted']:
                            auth['interrupted'] = True
                            route.fulfill(status=401)
                        else:
                            auth['renewed'] = True
                            route.continue_()

                    page.route('**/api/automation', expire_once)
                    page.reload()
                    expect(page.locator('#auto-job-list')).to_contain_text('Waiting for the resume builder')  # in the card
                    assert auth['interrupted'] and auth['renewed']
                    page.unroute('**/api/automation', expire_once)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    assert not [path for path in workspace.inbox.glob('*.json') if not path.name.startswith('.')]
                    scan(workspace.inbox, workspace.output, once=True, automate=True, overleaf=True,
                         browser_profile=workspace.root / 'fixture-profile')
                    expect(page.get_by_role('link', name='Download PDF', exact=True)).to_be_visible()
                    expect(page.locator('#auto-status')).to_be_hidden()  # progress shows in the card only
                    with page.expect_download() as downloaded:
                        page.get_by_role('link', name='Download PDF', exact=True).click()
                    assert downloaded.value.path().read_bytes().startswith(b'%PDF')
                    # Saved as Candidate_Name_Designation_vN.pdf, and the Overleaf PDF under the same name.
                    expected = 'Fresher_Synthetic_Full_Stack_Developer_v1.pdf'
                    assert downloaded.value.suggested_filename == expected, downloaded.value.suggested_filename
                    page.locator('#auto-job-list').get_by_role('button', name=re.compile('^More actions for')).click()
                    with page.expect_download() as downloaded:
                        page.get_by_role('link', name='Download Overleaf PDF', exact=True).click()
                    assert downloaded.value.path().read_bytes().startswith(b'%PDF')
                    assert downloaded.value.suggested_filename == expected, downloaded.value.suggested_filename
                    assert len(list(workspace.private_inbox.glob('private-*.json'))) == 1

                    def request(path, account, payload=None):
                        headers = {'Host': 'resumeops.example', 'Cf-Access-Jwt-Assertion': account,
                                   'Origin': PUBLIC, 'X-Dashboard-Token': 'test', 'Content-Type': 'application/json'}
                        data = json.dumps(payload).encode() if payload is not None else None
                        with urlopen(Request(origin + path, headers=headers, data=data), timeout=12) as response:
                            return json.load(response)

                    import base64
                    files = staging_documents(workspace.root)
                    docs = [{'role': TARGET, 'consent': CONSENT_VERSION, 'extension': path.suffix[1:],
                             'document': base64.b64encode(path.read_bytes()).decode()} for path in files]
                    jobs = [request('/api/automation', 'alice', document) for document in docs]
                    assert jobs[0] == request('/api/automation', 'alice', docs[0])
                    assert len({job['id'] for job in jobs}) == 3
                    assert request('/api/automation', 'bob')['jobs'] == []
                    deadline, answered = time.monotonic() + 25, set()
                    while time.monotonic() < deadline:
                        entries = request('/api/automation', 'alice')['jobs']
                        if len(entries) == 3 and all(entry['percent'] == 65 for entry in entries):
                            break
                        assert not any(entry['status'] == 'blocked' for entry in entries), entries
                        for entry in entries:
                            # Review the target-role skills and the supplied project's optional details together.
                            if entry['status'] == 'needs_input' and entry['id'] not in answered:
                                assert [q['id'] for q in entry['questions'] if q['field'] != 'bullets'] == [
                                    'skills', 'projects.0.details'], entry
                                # Short lines of the resume may be offered details in the same review, never other lines.
                                assert all(q['line_details'] and not q.get('suggestions') for q in entry['questions']
                                           if q['field'] == 'bullets'), entry
                                assert not entry['proposals'], entry
                                request('/api/automation/answer', 'alice', {
                                    'id': entry['id'], 'answers': {q['id']: q['value'] for q in entry['questions']}})
                                answered.add(entry['id'])
                        time.sleep(.15)
                    else:
                        raise AssertionError(entries)
                    scan(workspace.inbox, workspace.output, once=True, automate=True, overleaf=True,
                         browser_profile=workspace.root / 'fixture-profile')
                    results = request('/api/automation', 'alice')['jobs']
                    assert len(results) == 3 and all(item['status'] == 'complete' and item['percent'] == 100
                                                     for item in results), results
                    result = results[0]
                    timeline = result['execution']
                    keys = [row['key'] for row in timeline]
                    ordered = ['submission', 'files', 'facts', 'role', 'confirmation', 'experience',
                               'skills', 'education', 'objective', 'ai_verify', 'ats', 'latex', 'pdf',
                               'overleaf', 'remote_verify', 'verify', 'delivery']
                    assert [keys.index(key) for key in ordered] == sorted(keys.index(key) for key in ordered), keys
                    assert all(row['started'] <= row['ended'] and row['seconds'] >= 0
                               for row in timeline if row['status'] == 'completed'), timeline
                    assert result['execution'] == request('/api/automation', 'alice')['jobs'][0]['execution']
                    assert 'pending_stages' not in result
                    artifact = '/api/revision?' + urlencode({'key': result['revision']})
                    assert request(artifact, 'alice')['profile']['experience'][0]['position'] == 'UI Developer'
                    for path in (artifact, '/api/artifact?' + urlencode({
                            'key': result['revision'], 'name': 'resume.pdf'})):
                        try:
                            request(path, 'bob')
                        except HTTPError as error:
                            assert error.code == 404
                        else:
                            raise AssertionError('Cross-account artifact was readable')
                    assert not request('/api/status', 'alice')['revisions']
                    assert not list(workspace.output.glob('*/*/result.json'))

                    # Model a refresh of one owner-scoped card without creating another build.
                    long_name = 'Synthetic Applicant With a Long Name Used for Responsive Layout Verification'
                    card_job = {**result, 'candidate': long_name}
                    view = browser.new_page(viewport={'width': 390, 'height': 840})
                    view.route('**/api/automation', lambda route: route.fulfill(json={'jobs': [card_job], 'ready': True}))
                    view.goto(origin)
                    card = view.locator('#auto-job-list > li').first
                    expect(card.get_by_text(long_name, exact=True)).to_be_visible()
                    card.get_by_text('Live Execution Flow').click()
                    expect(card.locator('.auto-execution')).to_have_attribute('open', '')
                    expect(card.locator('.auto-milestones > li')).to_have_count(6)
                    expect(card.locator('.auto-milestones > li').last).to_have_attribute('data-state', 'completed')
                    expect(card.get_by_text('ATS validation', exact=True)).to_be_hidden()
                    card.get_by_text('Advanced Details', exact=True).click()
                    expect(card.get_by_text('ATS validation', exact=True)).to_be_visible()
                    expect(card.get_by_text('IST', exact=False).first).to_be_visible()
                    card_job['execution'] = [dict(event) for event in timeline]
                    card_job['execution'][-1]['reason'] = 'Refreshed verification fixture'
                    expect(card.get_by_text('Refreshed verification fixture', exact=True)).to_be_visible()
                    expect(card.locator('.auto-execution')).to_have_attribute('open', '')
                    expect(card.locator('.auto-execution-advanced')).to_have_attribute('open', '')
                    for width in (390, 768, 1280):
                        view.set_viewport_size({'width': width, 'height': 840})
                        assert view.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
                        assert card.evaluate('node => node.scrollWidth <= node.clientWidth + 1'), (
                            width, card.evaluate('''node => {
                              const right = node.getBoundingClientRect().right;
                              return [...node.querySelectorAll('*')].filter(el => el.getBoundingClientRect().right > right + 1)
                                .map(el => [el.className, Math.round(el.getBoundingClientRect().right - right)]);
                            }'''))
                        assert card.locator('.auto-name').evaluate('node => node.scrollWidth <= node.clientWidth + 1'), width
                    # Current job state supersedes outdated processing on a review or retry.
                    first = timeline[0]['started']
                    running = {'key': 'files', 'status': 'processing', 'started': first + .1}
                    card_job.update(status='needs_input', stage='Needs your input', percent=20, execution=[
                        timeline[0], running, {'key': 'confirmation', 'status': 'awaiting_confirmation',
                                               'started': first + .2}],
                        questions=[{'id': 'source_text', 'field': 'source_text', 'label': 'Confirm the missing fact'}])
                    milestones = card.locator('.auto-milestones > li')
                    expect(milestones.nth(1)).to_have_attribute('data-state', 'awaiting_confirmation')
                    expect(card.locator('.auto-milestone[data-state=processing]')).to_have_count(0)
                    expect(card.get_by_label('Confirm the missing fact')).to_be_hidden()
                    card.get_by_role('button', name='Review and confirm').click()
                    expect(card.get_by_label('Confirm the missing fact')).to_be_focused()
                    card.get_by_text('Live Execution Flow', exact=True).click()
                    card.get_by_role('button', name='Needs your input', exact=True).click()
                    expect(card.get_by_label('Confirm the missing fact')).to_be_focused()
                    card_job.update(status='retrying', stage='Reading candidate evidence', error='Temporary service failure',
                                    execution=[timeline[0], {**running, 'status': 'retrying'}])
                    expect(milestones.nth(1)).to_have_attribute('data-state', 'retrying')
                    expect(card.locator('.auto-execution')).not_to_have_attribute('open', '')
                    card.get_by_text('Live Execution Flow', exact=True).click()
                    expect(card.locator('.auto-flow-next')).to_contain_text('Temporary service failure')
                    card_job.update(status='blocked', execution=[timeline[0], {**running, 'status': 'failed'}])
                    expect(milestones.nth(1)).to_have_attribute('data-state', 'failed')
                    card_job.update(status='processing', execution=[
                        timeline[0], {'key': 'draft', 'status': 'completed', 'started': first + .1,
                                      'ended': first + .2, 'seconds': .1},
                        {**running, 'started': first + .3}])
                    expect(milestones.nth(1)).to_have_attribute('data-state', 'processing')
                    expect(milestones.nth(2)).to_have_attribute('data-state', 'pending')
                    card_job.update(status='complete', execution=None)
                    expect(card.get_by_text('Execution metrics unavailable for this resume.')).to_be_visible()
                    browser.close()
            finally:
                server.shutdown()
                server.RequestHandlerClass.stop_imports()


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(AutomationContract)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        sys.exit(1)
    check()
    print('Automation acceptance passed: one submit, mobile, refresh, real PDF, download, deduplication and account isolation.')
