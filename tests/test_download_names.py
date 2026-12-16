"""Resume PDFs download as Candidate_Name_Designation_vN.pdf from every page (My Resumes, History, Candidates, the
Overleaf PDF and the candidate's status page), with names Windows accepts. Fictional candidates only."""
import hashlib
import json
import os
import random
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'dashboard'))
from download_names import (RESERVED, content_disposition, designation, resume_filename,  # noqa: E402
                            safe_filename)
from resume_dashboard import Workspace, handler  # noqa: E402

WEB = 'https://resumeops.test'
OPERATOR = 'admin@example.com'


class Access:
    def accepts(self, token):
        return token == OPERATOR

    def claims(self, token):
        return {'email': token, 'exp': time.time() + 3600} if self.accepts(token) else None


def owner(email):
    return hashlib.sha256((WEB + '\0' + email).encode('utf-8')).hexdigest()


def windows_safe(name):
    stem = name.rsplit('.', 1)[0]
    return (not any(char in '<>:"/\\|?*' or ord(char) < 32 for char in name)
            and not name.endswith(('.', ' ')) and stem.split('.')[0].upper() not in RESERVED
            and 0 < len(name) <= 130)


class FilenameTests(unittest.TestCase):
    def test_candidate_designation_and_version(self):
        self.assertEqual(resume_filename('Asha Example', 'Frontend Developer', 2),
                         'Asha_Example_Frontend_Developer_v2.pdf')
        self.assertEqual(resume_filename('  Ravi   Kumar  ', 'React.js Developer', 1), 'Ravi_Kumar_React.js_Developer_v1.pdf')
        self.assertEqual(resume_filename('Asha Example', '.NET Developer', 1), 'Asha_Example_.NET_Developer_v1.pdf')
        self.assertEqual(resume_filename('', '', 1), 'Candidate_Resume_v1.pdf')

    def test_characters_windows_refuses_are_dropped(self):
        self.assertEqual(resume_filename('Asha: <Ex/am\\ple>?', 'UI/UX | "Lead"*', 1), 'Asha_Ex_am_ple_UI_UX_Lead_v1.pdf')
        # Control and formatting characters (a right-to-left override could disguise the extension).
        self.assertEqual(resume_filename('Asha\x00\x1f‮Example\t', 'AI / ML Engineer', 3),
                         'Asha_Example_AI_ML_Engineer_v3.pdf')

    def test_no_trailing_dots_or_spaces_and_no_reserved_names(self):
        self.assertEqual(safe_filename('Report. . ', '.pdf'), 'Report.pdf')
        self.assertEqual(safe_filename('CON', '.pdf'), '_CON.pdf')
        self.assertEqual(safe_filename('nul', '.pdf'), '_nul.pdf')
        self.assertEqual(safe_filename('com1.tar', '.pdf'), '_com1.tar.pdf')
        self.assertEqual(safe_filename('...', '.pdf'), 'Resume.pdf')
        self.assertEqual(resume_filename('Asha Example Jr.', 'Developer.', 1), 'Asha_Example_Jr_Developer_v1.pdf')

    def test_length_is_bounded(self):
        name = resume_filename('Asha ' + 'Example ' * 40, 'Senior ' * 30 + 'Developer', 12)
        self.assertLessEqual(len(name), 125)
        self.assertTrue(name.startswith('Asha_Example_Example'))
        self.assertTrue(name.endswith('_v12.pdf'))
        self.assertTrue(windows_safe(name), name)

    def test_any_text_gives_a_windows_safe_name(self):
        rng = random.Random(7)
        alphabet = 'aZ09 ._-<>:"/\\|?*\x00\x07\x1f\x7fé‮​中क '
        for _ in range(2000):
            candidate = ''.join(rng.choice(alphabet) for _ in range(rng.randint(0, 80)))
            role = ''.join(rng.choice(alphabet) for _ in range(rng.randint(0, 80)))
            for ascii_only in (False, True):
                name = resume_filename(candidate, role, rng.randint(1, 30), ascii_only=ascii_only)
                self.assertTrue(windows_safe(name), repr(name))
                if ascii_only:
                    name.encode('ascii')

    def test_content_disposition_has_utf8_and_ascii_names(self):
        header = content_disposition('José Núñez', 'Développeur Frontend', 2)
        header.encode('latin-1')  # http.server writes headers as latin-1; this one must be ASCII
        self.assertTrue(header.startswith('attachment; filename="Jose_Nunez_Developpeur_Frontend_v2.pdf"; '))
        self.assertEqual(unquote(header.split("filename*=UTF-8''")[1]),
                         'José_Núñez_Développeur_Frontend_v2.pdf')
        self.assertIn('filename="Candidate_Data_Analyst_v1.pdf"', content_disposition('王伟', 'Data Analyst', 1))
        self.assertTrue(content_disposition('A', 'B', 1, disposition='inline').startswith('inline; '))

    def test_designation_from_the_published_revision(self):
        self.assertEqual(designation({'ats': {'role': 'frontend-developer'}}, {}), 'Frontend Developer')
        self.assertEqual(designation({'ats': {'role': 'custom', 'role_title': 'Site Reliability Lead'}}, {}),
                         'Site Reliability Lead')
        self.assertEqual(designation({}, {'headline': 'QA Engineer'}), 'QA Engineer')
        self.assertEqual(designation({}, {'headline': 'A long sentence ' * 10}), '')


class ServedNameTests(unittest.TestCase):
    """The names /api/artifact sends: every page downloads through it and saves under the name it gives."""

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
        self.private = self.workspace.private_output / f'private-{owner(OPERATOR)}'

    def revision(self, root, name, candidate, ats, built):
        folder = root / name
        folder.mkdir(parents=True)
        (folder / 'result.json').write_text(json.dumps({'candidate': candidate, 'model': 'stand-in', 'ats': ats,
                                                        'pdf_checks': {'pages': 1}}), encoding='utf-8')
        (folder / 'profile.json').write_text(json.dumps({'full_name': candidate}), encoding='utf-8')
        for item in ('resume.pdf', 'overleaf.pdf', 'main.tex'):
            (folder / item).write_bytes(b'%PDF-1.5 fictional\n' if item.endswith('.pdf') else b'\\documentclass{article}')
        os.utime(folder / 'resume.pdf', (built, built))
        # A later Overleaf refresh rewrites result.json; the version follows the PDF, not this.
        os.utime(folder / 'result.json', (time.time(), time.time()))
        return f'{root.name}/{name}'

    def get(self, key, name, download=True):
        query = {'key': key, 'name': name, **({'download': '1'} if download else {})}
        request = Request(self.origin + '/api/artifact?' + urlencode(query),
                          headers={'Host': 'resumeops.test', 'X-Forwarded-Proto': 'https',
                                   'Cf-Access-Jwt-Assertion': OPERATOR})
        try:
            with urlopen(request, timeout=30) as response:
                return response.status, response.headers.get('Content-Disposition'), response.read()
        except HTTPError as error:
            return error.code, None, error.read()

    def test_versions_of_a_resume_get_distinct_names(self):
        frontend = {'role': 'frontend-developer', 'template': 'standard'}
        now = time.time()
        second = self.revision(self.private, 'b1', 'Asha Example', frontend, now - 100)
        first = self.revision(self.private, 'f2', 'Asha Example', frontend, now - 500)
        analyst = self.revision(self.private, 'a3', 'Asha Example', {'role': 'data-analyst', 'template': 'standard'},
                                now - 50)
        other = self.revision(self.private, 'c4', 'Ravi Example', frontend, now - 10)
        expected = {first: 'Asha_Example_Frontend_Developer_v1.pdf', second: 'Asha_Example_Frontend_Developer_v2.pdf',
                    analyst: 'Asha_Example_Data_Analyst_v1.pdf', other: 'Ravi_Example_Frontend_Developer_v1.pdf'}
        for key, filename in expected.items():
            for artifact in ('resume.pdf', 'overleaf.pdf'):  # the Overleaf PDF is named like the resume
                status, disposition, body = self.get(key, artifact)
                self.assertEqual(status, 200)
                self.assertEqual(body, b'%PDF-1.5 fictional\n')
                self.assertEqual(disposition, f"attachment; filename=\"{filename}\"; filename*=UTF-8''{filename}")
        # Preview opens in the browser, named the same for "Save".
        self.assertEqual(self.get(first, 'resume.pdf', download=False)[1],
                         'inline; filename="Asha_Example_Frontend_Developer_v1.pdf"; '
                         "filename*=UTF-8''Asha_Example_Frontend_Developer_v1.pdf")
        # Only PDFs are renamed.
        self.assertEqual(self.get(first, 'main.tex')[1], 'attachment; filename="main.tex"')

    def test_shared_history_revision_with_a_custom_role(self):
        shared = self.workspace.output / 'asha-example'
        key = self.revision(shared, 'resume-20261203', 'Asha Éxample',
                            {'role': 'custom', 'role_title': 'UI/UX Designer', 'template': 'standard'}, time.time())
        status, disposition, _ = self.get(key, 'resume.pdf')
        self.assertEqual(status, 200)
        self.assertEqual(disposition, 'attachment; filename="Asha_Example_UI_UX_Designer_v1.pdf"; '
                                      "filename*=UTF-8''Asha_%C3%89xample_UI_UX_Designer_v1.pdf")


if __name__ == '__main__':
    unittest.main()
