"""Server side of session resilience: token refresh endpoint, sign-in return page, and imports that survive a lost
reply (the public form's resume prefill)."""
import json
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from durable_imports import DurableImports, ImportConflict  # noqa: E402
from resume_dashboard import Workspace, handler  # noqa: E402


class SessionApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Workspace(Path(self.temp.name), code_root=ROOT)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.workspace, '', 'first-token'))
        self.origin = f'http://127.0.0.1:{self.server.server_port}'
        self.server.RequestHandlerClass = handler(self.workspace, self.origin, 'first-token')
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.RequestHandlerClass.stop_imports()
        self.server.server_close()
        self.temp.cleanup()

    def get(self, path, headers=None):
        with urlopen(Request(self.origin + path, headers=headers or {}), timeout=5) as response:
            return response.status, response.read()

    def test_session_endpoint_returns_the_current_token_after_a_restart(self):
        status, body = self.get('/api/session')
        self.assertEqual((status, json.loads(body)['token']), (200, 'first-token'))
        self.server.RequestHandlerClass = handler(self.workspace, self.origin, 'second-token')  # redeploy
        self.assertEqual(json.loads(self.get('/api/session')[1])['token'], 'second-token')

    def test_session_endpoint_is_refused_without_access(self):
        # A request that is neither loopback nor carrying a valid Access token is denied.
        with self.assertRaises(HTTPError) as denied:
            self.get('/api/session', {'Cf-Access-Jwt-Assertion': 'forged'})
        self.assertEqual(denied.exception.code, 403)
        self.assertIn(b'access denied', denied.exception.read())

    def test_request_bound_to_a_different_account_is_denied(self):
        owner = json.loads(self.get('/api/session')[1])['owner']
        self.assertEqual(self.get('/api/status', {'X-Resume-Owner': owner})[0], 200)
        with self.assertRaises(HTTPError) as denied:
            self.get('/api/status', {'X-Resume-Owner': 'different-account'})
        self.assertEqual(denied.exception.code, 403)

    def test_sign_in_return_page_notifies_the_waiting_tab(self):
        status, body = self.get('/auth/renewed')
        self.assertEqual(status, 200)
        self.assertIn(b'<script defer src="/auth-renewed.js"></script>', body)
        self.assertNotIn(b'<script>', body)
        status, script = self.get('/auth-renewed.js')
        self.assertEqual(status, 200)
        for marker in (b"BroadcastChannel('resumeops-auth')", b'resumeops.authRenewed', b'window.close()',
                       b"location.replace('/')"):
            self.assertIn(marker, script)
        # Every page returns to the dashboard, including pages opened before the legacy pages were removed.
        self.assertNotIn(b"location.replace('/workflow')", script)
        self.assertNotIn(b"location.replace('/ai-builder')", script)

    def test_finished_import_can_be_fetched_again_if_the_reply_was_lost(self):
        imports = DurableImports(Path(self.temp.name), lambda extension, data, report=None: {
            'profile': {'full_name': 'Lost Reply Example'}, 'source': 'text'})
        try:
            self.check_import(imports)
        finally:
            imports.stop()  # before tearDown removes the folder: Windows keeps an open database's folder

    def check_import(self, imports):
        self.assertIn(imports.enqueue('owner', 'a' * 32, '.txt', b'x' * 200)['status'], ('queued', 'processing', 'complete'))
        for _ in range(100):
            result = imports.get('owner', 'a' * 32)
            if result['status'] == 'complete':
                break
            time.sleep(0.05)
        self.assertEqual(result['profile']['full_name'], 'Lost Reply Example')
        again = imports.get('owner', 'a' * 32)  # the first reply was lost in transit
        self.assertEqual(again['profile']['full_name'], 'Lost Reply Example')
        # The same upload re-sent after a sign-in is not processed twice; different data under its id is refused.
        self.assertEqual(imports.enqueue('owner', 'a' * 32, '.txt', b'x' * 200)['status'], 'complete')
        with self.assertRaises(ImportConflict):
            imports.enqueue('owner', 'a' * 32, '.txt', b'y' * 200)
        self.assertIsNone(imports.get('another owner', 'a' * 32))


if __name__ == '__main__':
    unittest.main()
