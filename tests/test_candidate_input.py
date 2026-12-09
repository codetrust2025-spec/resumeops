"""Preview Input and Download Input on the Candidates page: what the candidate submitted, exactly as submitted, at every
status, for operator accounts only, as a page and as Candidate_Name_Designation_Input.pdf. Nothing AI-generated is
included and no record changes. Fictional candidates only."""
import base64
import hashlib
import html
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'dashboard'))
from automation_jobs import AutomationJobs  # noqa: E402
from candidate_input import InputPdfError, document, input_disposition, input_filename, input_pdf  # noqa: E402
from download_names import RESERVED  # noqa: E402
from intake import IntakeDesk  # noqa: E402
from resume_dashboard import Workspace, handler  # noqa: E402

WEB = 'https://resumeops.test'
OPERATOR = 'admin@example.com'
MEMBER = 'member@example.com'  # signed in through Access, but not an operator account
# A real 1x1 PNG: the stored photo must pass the intake's own photo check to be shown.
PHOTO = ('data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAAB'
         'JRU5ErkJggg==')
AI_MARKERS = ('AI-DRAFTED-BULLET-7731', 'AI-FACT-HEADLINE-7731', 'AI-PROFILE-SUMMARY-7731')


def key():
    return base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip('=')


def application(n=0, **extra):
    data = {'consent': True, 'website': '', 'role': 'Java Backend Developer', 'full_name': f'Asha Example {n}',
            'email': f'asha.{n}@example.com', 'phone': '+91 90000 1%04d' % n, 'location': 'Pune, Maharashtra',
            'linkedin': 'https://www.linkedin.com/in/asha-example', 'github': 'https://github.com/asha-example',
            'portfolio': '', 'role_note': 'Typed into a field this test does not know',
            'skills': 'Java, Spring Boot,\nMySQL & <JUnit>', 'years_of_experience': '3', 'fresher': False,
            'education': [{'degree': 'B.Tech', 'university': 'Example Institute (fictional)', 'graduation_year': '2021',
                           'specialization': 'Computer Science', 'cgpa': '8.4'}],
            'work_experience': [{'company': 'Example Labs (fictional)', 'position': 'Software Engineer',
                                 'start': 'Jan 2022', 'end': 'Present', 'location': 'Pune',
                                 'responsibilities': 'Built order APIs with Java.\n  Wrote JUnit tests for them.'}],
            'projects': [{'name': f'Order Service {n}', 'stack': 'Java, Spring Boot, MySQL',
                          'description': 'Built order endpoints.'}],
            'certifications': 'Oracle Certified Professional: Java SE 17 (fictional)',
            'achievements': 'Won the Example Labs hackathon (fictional)',
            'photo': PHOTO, 'dob': '1997-03-21', 'preferred_location': 'Bengaluru',
            'current_salary': '6.5 LPA', 'salary_type': 'Fixed + variable'}
    data.update(extra)
    return data


# Every value the candidate typed, as it must appear (exactly, line breaks and spacing kept).
def typed_values(form):
    values = [form[k] for k in ('full_name', 'email', 'phone', 'location', 'linkedin', 'github', 'skills', 'role',
                                'years_of_experience', 'dob', 'preferred_location', 'current_salary', 'salary_type',
                                'certifications', 'achievements', 'role_note')]
    for name in ('education', 'work_experience', 'projects'):
        values += [value for row in form[name] for value in row.values() if value]
    return values


def windows_safe(name):
    stem = name.rsplit('.', 1)[0]
    return (not any(char in '<>:"/\\|?*' or ord(char) < 32 for char in name)
            and not name.endswith(('.', ' ')) and stem.split('.')[0].upper() not in RESERVED
            and 0 < len(name) <= 130)


def chromium_ready():
    """Whether this machine can print the PDF; CI requires it (RESUME_BUILDER_REQUIRE_BROWSER)."""
    if shutil.which('pdftotext') is None:
        return False
    try:
        input_pdf({'candidate': 'RO-ABCDEFGHJK', 'created': 0, 'form': {'full_name': 'Probe'}})
        return True
    except InputPdfError:
        return False


def pdf_text(data):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'input.pdf'
        path.write_bytes(data)
        return subprocess.run(['pdftotext', '-enc', 'UTF-8', str(path), '-'], capture_output=True, encoding='utf-8',
                              timeout=30, check=True).stdout


class FilenameTests(unittest.TestCase):
    def test_candidate_designation_input(self):
        self.assertEqual(input_filename({'full_name': 'Arun Sample', 'role': 'Java Backend Developer'}),
                         'Arun_Sample_Java_Backend_Developer_Input.pdf')
        self.assertEqual(input_filename({'full_name': '  Ravi   Kumar ', 'role': '.NET Developer'}),
                         'Ravi_Kumar_.NET_Developer_Input.pdf')
        self.assertEqual(input_filename({}), 'Candidate_Application_Input.pdf')
        self.assertEqual(input_filename(None), 'Candidate_Application_Input.pdf')

    def test_the_windows_rules_of_download_names_apply(self):
        self.assertEqual(input_filename({'full_name': 'Asha: <Ex/am\\ple>?', 'role': 'UI/UX | "Lead"*'}),
                         'Asha_Ex_am_ple_UI_UX_Lead_Input.pdf')
        self.assertEqual(input_filename({'full_name': 'Asha\x00‮Example', 'role': 'AI / ML Engineer.'}),
                         'Asha_Example_AI_ML_Engineer_Input.pdf')
        # Only a bare device name is reserved; the suffix makes this one an ordinary name.
        self.assertEqual(input_filename({'full_name': 'CON', 'role': ''}), 'CON_Application_Input.pdf')
        rng = random.Random(11)
        alphabet = 'aZ09 ._-<>:"/\\|?*\x00\x07\x1f\x7fé‮​中क '
        for _ in range(1500):
            form = {'full_name': ''.join(rng.choice(alphabet) for _ in range(rng.randint(0, 90))),
                    'role': ''.join(rng.choice(alphabet) for _ in range(rng.randint(0, 90)))}
            for ascii_only in (False, True):
                name = input_filename(form, ascii_only)
                self.assertTrue(windows_safe(name) and name.endswith('_Input.pdf'), repr(name))

    def test_content_disposition_carries_utf8_and_ascii_names(self):
        header = input_disposition({'full_name': 'José Núñez', 'role': 'Développeur Frontend'})
        header.encode('latin-1')  # http.server writes headers as latin-1
        self.assertTrue(header.startswith('attachment; filename="Jose_Nunez_Developpeur_Frontend_Input.pdf"; '))
        self.assertEqual(unquote(header.split("filename*=UTF-8''")[1]), 'José_Núñez_Développeur_Frontend_Input.pdf')


class DocumentTests(unittest.TestCase):
    def test_every_submitted_value_is_shown_as_typed_and_nothing_is_interpreted(self):
        form = application()
        page = document({'candidate': 'RO-ABCDEFGHJK', 'created': time.time(), 'form': form})
        for value in typed_values(form):
            self.assertIn(html.escape(value), page, value)
        self.assertNotIn('<JUnit>', page, 'markup the candidate typed is text, never markup')
        self.assertIn('src="' + PHOTO + '"', page, 'the passport photo, inline')
        for heading in ('Personal details', 'Recruiter details', 'Target role', 'Skills', 'Work experience',
                        'Education', 'Projects', 'Certifications', 'Achievements', 'Other details'):
            self.assertIn(f'<h2>{heading}</h2>', page)
        self.assertIn('Role note', page, 'a field the form adds later is still shown')
        self.assertIn('white-space: pre-wrap', page, 'line breaks and spacing as typed')
        self.assertIn("default-src 'none'", page, 'the page loads nothing from anywhere')
        self.assertNotIn('<script', page.lower())
        self.assertIn('no AI-generated or AI-modified content', page)

    def test_a_fresher_and_a_photo_the_check_refuses(self):
        form = application(fresher=True, work_experience=[], photo='data:image/gif;base64,R0lGODlh')
        page = document({'candidate': 'RO-ABCDEFGHJK', 'created': 0, 'form': form})
        self.assertIn('Fresher: no employment entered.', page)
        self.assertIn('No photo', page)
        self.assertNotIn('R0lGODlh', page)


class Access:
    def accepts(self, token):
        return token in (OPERATOR, MEMBER)

    def claims(self, token):
        return {'email': token, 'exp': time.time() + 3600} if self.accepts(token) else None


class EndpointTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Workspace(Path(directory.name), code_root=ROOT)
        (self.workspace.root / '.resumeops-queue-paused').write_text('{}', encoding='utf-8')
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.workspace, '', 'token'))
        self.origin = f'http://127.0.0.1:{server.server_port}'
        with patch.dict('os.environ', {'RESUMEOPS_OPERATOR_ACCOUNTS': OPERATOR}):
            server.RequestHandlerClass = handler(self.workspace, self.origin, 'token', web_origin=WEB,
                                                 access_verifier=Access())
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.RequestHandlerClass.stop_imports)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.jobs = AutomationJobs(self.workspace)
        self.jobs.start = lambda: None  # nothing is prepared in these tests
        self.desk = IntakeDesk(self.workspace, self.jobs)
        self.form = application()
        self.secret = key()
        self.candidate = self.desk.submit(self.form, self.secret)['candidate']

    def get(self, path, account=OPERATOR, headers=None, **query):
        sent = {'Host': 'resumeops.test', 'X-Forwarded-Proto': 'https', **(headers or {})}
        if account:
            sent['Cf-Access-Jwt-Assertion'] = account
        request = Request(self.origin + path + ('?' + urlencode(query) if query else ''), headers=sent)
        try:
            with urlopen(request, timeout=120) as response:
                return response.status, dict(response.headers), response.read()
        except HTTPError as error:
            return error.code, dict(error.headers), error.read()

    def records(self):
        """Every stored record, to show that previewing and downloading change none."""
        with closing(self.jobs.connection()) as db:
            return {table: db.execute(f'SELECT * FROM {table} ORDER BY rowid').fetchall()
                    for table in ('intake', 'intake_runs', 'automation')}

    def test_the_operator_previews_the_input_exactly_as_submitted(self):
        status, headers, body = self.get('/api/intake/input', candidate=self.candidate)
        self.assertEqual(status, 200)
        self.assertTrue(headers['Content-Type'].startswith('text/html'))
        self.assertIn("img-src data:", headers['Content-Security-Policy'])
        self.assertIn("frame-ancestors 'none'", headers['Content-Security-Policy'])
        page = body.decode('utf-8')
        for value in typed_values(self.form):
            self.assertIn(html.escape(value), page, value)
        self.assertIn('src="' + PHOTO + '"', page)
        self.assertIn(self.candidate, page)

    def test_only_operator_accounts_may_open_the_input(self):
        for download in ({}, {'download': '1'}):
            query = {'candidate': self.candidate, **download}
            status, _, body = self.get('/api/intake/input', account=MEMBER, **query)
            self.assertEqual(status, 403, 'a signed-in account that is not an operator is refused')
            self.assertNotIn(b'Asha', body)
            self.assertEqual(self.get('/api/intake/input', account=None, **query)[0], 403, 'no Access sign-in')
            self.assertEqual(self.get('/api/intake/input', account='forged', **query)[0], 403, 'a forged assertion')
            # The candidate's own private key opens nothing of the operator's, on either address.
            mine = {'X-Candidate-Id': self.candidate, 'X-Candidate-Key': self.secret}
            self.assertEqual(self.get('/api/intake/input', account=None, headers=mine, **query)[0], 403)
            for path in ('/apply/api/input', '/apply/api/intake/input', '/apply/api/intake/input/'):
                status, _, body = self.get(path, account=None, headers=mine, **query)
                self.assertEqual(status, 404, path)
                self.assertNotIn(b'Asha', body)

    def test_unknown_and_deleted_applications_are_not_found(self):
        self.assertEqual(self.get('/api/intake/input', candidate='RO-ZZZZZZZZZZ')[0], 404)
        self.assertEqual(self.get('/api/intake/input', candidate='../intake')[0], 404)
        self.assertEqual(self.get('/api/intake/input')[0], 404)
        self.desk.delete_application(self.candidate)
        self.assertEqual(self.get('/api/intake/input', candidate=self.candidate)[0], 404)
        self.assertEqual(self.get('/api/intake/input', candidate=self.candidate, download='1')[0], 404)

    def test_no_ai_content_at_any_status_and_no_record_changes(self):
        statuses = []
        page = self.get('/api/intake/input', candidate=self.candidate)[2].decode('utf-8')
        statuses.append(('not started', page))
        started = self.desk.start(self.candidate, hashlib.sha256(b'operator').hexdigest())
        # What the AI made from the application: facts, drafts and the resume's profile. None of it is the input.
        with closing(self.jobs.connection()) as db, db:
            db.execute('UPDATE automation SET facts=?, job=?, notice=? WHERE id=?',
                       (json.dumps({'headline': AI_MARKERS[1], 'experience': [{'bullets': [AI_MARKERS[0]]}]}),
                        json.dumps({'drafts': [AI_MARKERS[0]]}), AI_MARKERS[0], started['job']))
        folder = self.workspace.private_output / f'private-{started["owner"]}' / 'rev1'
        folder.mkdir(parents=True)
        (folder / 'profile.json').write_text(json.dumps({'summary': AI_MARKERS[2], 'full_name': 'Asha Example 0'}),
                                             encoding='utf-8')
        for status in ('queued', 'processing', 'needs_input', 'blocked', 'complete'):
            with closing(self.jobs.connection()) as db, db:
                db.execute('UPDATE automation SET status=? WHERE id=?', (status, started['job']))
            code, _, body = self.get('/api/intake/input', candidate=self.candidate)
            self.assertEqual(code, 200, status)
            statuses.append((status, body.decode('utf-8')))
        before = self.records()
        for status, page in statuses:
            for marker in AI_MARKERS:
                self.assertNotIn(marker, page, status)
            self.assertIn(html.escape(self.form['work_experience'][0]['responsibilities']), page, status)
        self.assertEqual({page for _, page in statuses}, {statuses[0][1]}, 'the same input at every status')
        self.get('/api/intake/input', candidate=self.candidate)
        self.get('/api/intake/input', candidate=self.candidate, download='1')
        self.assertEqual(self.records(), before, 'previewing and downloading change no record')

    def test_a_correction_is_shown_as_the_candidate_last_submitted_it(self):
        corrected = application(location='Hyderabad, Telangana', photo='')  # a correction keeps the photo on file
        self.desk.submit(corrected, self.secret, self.candidate)
        page = self.get('/api/intake/input', candidate=self.candidate)[2].decode('utf-8')
        self.assertIn('Hyderabad, Telangana', page)
        self.assertNotIn('Pune, Maharashtra', page)
        self.assertIn('src="' + PHOTO + '"', page)

    def test_download_input_is_a_pdf_named_candidate_designation_input(self):
        if not chromium_ready():
            if os.environ.get('RESUME_BUILDER_REQUIRE_BROWSER'):
                self.fail('Chromium (Playwright) and pdftotext are required to print the input PDF')
            self.skipTest('Chromium or pdftotext missing')
        status, headers, body = self.get('/api/intake/input', candidate=self.candidate, download='1')
        self.assertEqual(status, 200, body[:300])
        self.assertEqual(headers['Content-Type'], 'application/pdf')
        self.assertEqual(headers['Content-Disposition'],
                         'attachment; filename="Asha_Example_0_Java_Backend_Developer_Input.pdf"; '
                         "filename*=UTF-8''Asha_Example_0_Java_Backend_Developer_Input.pdf")
        self.assertTrue(body.startswith(b'%PDF-'))
        text = ' '.join(pdf_text(body).split())
        for value in typed_values(self.form):
            self.assertIn(' '.join(value.split()), text, value)
        for heading in ('Personal details', 'Recruiter details', 'Target role', 'Skills', 'Work experience',
                        'Education', 'Projects', 'Certifications', 'Achievements'):
            self.assertIn(heading, text)
        self.assertIn(self.candidate, text)

    def test_the_pdf_is_refused_with_a_clear_answer_when_it_cannot_be_printed(self):
        with patch('candidate_input.input_pdf', side_effect=InputPdfError('The input PDF could not be prepared.')):
            status, _, body = self.get('/api/intake/input', candidate=self.candidate, download='1')
        self.assertEqual(status, 503)
        self.assertEqual(json.loads(body)['error'], 'The input PDF could not be prepared.')


class CandidatesPageTests(unittest.TestCase):
    def test_every_application_row_offers_both_input_actions(self):
        script = (ROOT / 'dashboard' / 'candidates.js').read_text(encoding='utf-8')
        self.assertIn("'Preview Input'", script)
        self.assertIn("'Download Input'", script)
        self.assertIn("/api/intake/input?", script)
        self.assertIn('outputs.append(...inputActions(entry), more, key, drop);', script,
                      'offered on every listed application, whatever its status')


if __name__ == '__main__':
    unittest.main()
