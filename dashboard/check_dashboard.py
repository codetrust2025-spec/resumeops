"""HTTP integration check of the one dashboard with an isolated copy of the deployed profile validator.

Since December 2026 the dashboard at / is the only signed-in interface: the classic builder's queue, draft, preview,
keyword, retry and log routes are gone, and the pages that used them redirect to /. This check covers what remains
over real HTTP: who may read and post, the homepage and its token, the classic addresses, document text extraction
for the form's prefill, watcher jobs and revisions in the status, and artifact downloads.
"""
import http.client
import io
import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zipfile import ZipFile

from resume_dashboard import LEGACY_PAGES, Workspace, handler


class DashboardTest(unittest.TestCase):
    def test_access_pages_and_existing_watcher_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shutil.copytree(BUILDER / 'resume_bot', root / 'resume_bot',
                            ignore=shutil.ignore_patterns('__pycache__'))
            workspace = Workspace(root)
            server = ThreadingHTTPServer(('127.0.0.1', 0), handler(workspace, '', 'token'))
            origin = f'http://127.0.0.1:{server.server_port}'
            phone_url = 'https://rtx.example.ts.net:8443'
            verifier = Mock()
            verifier.accepts.side_effect = lambda token: token == 'verified-user-token'
            verifier.claims.side_effect = lambda token: ({'email': 'someone@example.com'}
                                                         if token == 'verified-user-token' else None)
            server.RequestHandlerClass = handler(
                workspace, origin, 'token', phone_url, 'owner@example.com',
                web_origin='https://resumeops.tech', access_verifier=verifier,
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                headers = {'Origin': origin, 'X-Dashboard-Token': 'token',
                           'Content-Type': 'application/json'}
                # 3 seconds timed out now and then on a loaded CI runner (the first request warms the handler).
                request = lambda path, **kwargs: urlopen(Request(origin + path, **kwargs), timeout=12)
                phone_headers = {'Host': 'rtx.example.ts.net:8443', 'X-Forwarded-Proto': 'https'}
                with self.assertRaises(HTTPError) as anonymous:
                    request('/api/status', headers=phone_headers)
                self.assertEqual(anonymous.exception.code, 403)
                phone_headers['Tailscale-User-Login'] = 'owner@example.com'
                with request('/api/status', headers=phone_headers) as response:
                    self.assertEqual(response.status, 200)
                # A post from the phone must carry the phone's own origin as well as the token.
                with self.assertRaises(HTTPError) as wrong_origin:
                    request('/api/automation', data=b'{}', headers={**headers, **phone_headers})
                self.assertEqual(wrong_origin.exception.code, 403)
                with self.assertRaises(HTTPError) as valid_origin:
                    request('/api/automation', data=b'{}',
                            headers={**headers, **phone_headers, 'Origin': phone_url})
                # Authorized: it reaches the submission, which this isolated workspace (no watcher) cannot take yet.
                self.assertEqual((valid_origin.exception.code, json.load(valid_origin.exception)['error']),
                                 (503, 'The resume watcher version is not ready. Retry shortly.'))
                web_headers = {'Host': 'resumeops.tech', 'X-Forwarded-Proto': 'https'}
                with self.assertRaises(HTTPError) as anonymous:
                    request('/api/status', headers=web_headers)
                self.assertEqual(anonymous.exception.code, 403)
                for path in ('/', *LEGACY_PAGES):  # a redirect is no way around Cloudflare Access
                    with self.subTest(path=path), self.assertRaises(HTTPError) as denied:
                        request(path, headers=web_headers)
                    self.assertEqual(denied.exception.code, 403)
                web_headers['Cf-Access-Jwt-Assertion'] = 'verified-user-token'
                with request('/api/status', headers=web_headers) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(json.load(response)['jobs'], [])  # not an operator: no shared jobs
                with request('/') as response:
                    page = response.read()
                    self.assertIn(b'content="token"', page)
                    self.assertIn(b'/automation.js', page)
                with request('/automation.js') as response:
                    self.assertEqual(response.headers.get_content_type(), 'text/javascript')
                for path in LEGACY_PAGES:
                    with self.subTest(path=path):
                        connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=12)
                        connection.request('GET', path + '?step=2')
                        response = connection.getresponse()
                        self.assertEqual((response.status, response.getheader('Location')), (302, '/'))
                        connection.close()
                for path in ('/dashboard.js', '/builder.js', '/api/keywords?role=java-developer',
                             '/api/log?name=watcher.log', '/api/import-progress?id=' + 'a' * 32):
                    with self.subTest(path=path), self.assertRaises(HTTPError) as gone:
                        request(path, headers=headers)
                    self.assertEqual(gone.exception.code, 404)

                # Real DOCX text extraction, as the public form's prefill uses it, with a stand-in model.
                source = (BUILDER / 'examples/sample_candidate.json').read_bytes()
                docx = io.BytesIO()
                expected_text = 'Verified candidate résumé text. ' * 5
                with ZipFile(docx, 'w') as archive:
                    archive.writestr('word/document.xml',
                        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                        '<w:body><w:p><w:r><w:t>' + expected_text +
                        '</w:t></w:r></w:p></w:body></w:document>')
                stages = []
                with patch('resume_bot.ingest.extract_profile', return_value=json.loads(source)) as extract:
                    draft = workspace.draft('.docx', docx.getvalue(), lambda stage, metrics=None: stages.append(stage))
                self.assertEqual(draft['profile'], json.loads(source))
                self.assertEqual(draft['source'], expected_text)
                self.assertEqual(extract.call_args.args[0], expected_text)
                self.assertIn('Extracting candidate details with Ollama', stages)
                self.assertFalse(list((root / 'inbox').glob('*.json')))

                # A watcher job (as the dashboard's own submissions queue one) through to its finished revision.
                name = workspace.enqueue(source)['name']
                self.assertTrue((root / 'inbox' / name).is_file())
                self.assertFalse(workspace.enqueue(source)['created'])
                with request('/api/status') as response:
                    self.assertEqual(json.load(response)['jobs'][0]['status'], 'queued')
                now = time.time()
                (root / 'inbox/.resume-bot-state.json').write_text(json.dumps({
                    name: {'status': 'ok', 'last_attempt': now}}))
                (root / 'inbox/.resume-bot-health.json').write_text(json.dumps({'last_scan': now}))
                output = root / 'output/candidate/revision'
                output.mkdir(parents=True)
                (output / 'resume.pdf').write_bytes(b'%PDF fixture')
                (output / 'result.json').write_text(json.dumps({'candidate': 'Demo',
                    'pdf_checks': {'pages': 1},
                    'overleaf': {'url': 'https://www.overleaf.com/project/test123', 'pdf_sha256': 'fixture'}}))
                (root / 'logs').mkdir()
                (root / 'logs/watcher.log').write_text('OK resume processed')
                with request('/api/status') as response:
                    status = json.load(response)
                    self.assertTrue(status['healthy'])
                    self.assertEqual(status['jobs'][0]['status'], 'ok')
                    self.assertEqual(status['revisions'][0]['pages'], 1)
                query = urlencode({'key': 'candidate/revision', 'name': 'resume.pdf'})
                with request('/api/artifact?' + query) as response:
                    self.assertEqual(response.read(), b'%PDF fixture')
                with self.assertRaises(HTTPError) as other_account:  # an account that is not the operator
                    request('/api/artifact?' + query, headers=web_headers)
                self.assertEqual(other_account.exception.code, 404)
                traversal = urlencode({'key': '../..', 'name': 'resume.pdf'})
                with self.assertRaises(HTTPError) as denied:
                    request('/api/artifact?' + traversal)
                self.assertEqual(denied.exception.code, 404)
            finally:
                server.shutdown()
                server.RequestHandlerClass.stop_imports()
                server.server_close()
                thread.join()


if __name__ == '__main__':
    BUILDER = Path(sys.argv.pop(1)).resolve()
    unittest.main()
