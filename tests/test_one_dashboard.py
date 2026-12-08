"""One dashboard (December 2026).

https://resumeops.tech is the automated dashboard: Create Resume, My Resumes, History (operators) and the Candidates
tab. A feature audit folded the other three interfaces into it:
- the classic nine-step builder at /workflow. Its Generation history (the shared revisions, including the versions
  recovered after the 3 Dec reset) is the dashboard's History now.
- the AI builder at /ai-builder.
- Operations at /operations.

Their addresses, and the dashboard's old second address /automated, redirect to /. Their pages, scripts and API
routes are gone, so no setting, restart, deployment or reset can bring them back. The supervisor requires this layout
of a new release, and still accepts an older release so that a rollback works.
"""
import http.client
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'dashboard'))
import dashboard_supervisor  # noqa: E402
import resume_dashboard  # noqa: E402
from resume_dashboard import Workspace, handler  # noqa: E402

DASHBOARD = ROOT / 'dashboard'
WEB = 'https://resumeops.tech'
CONFIG = {'web_url': WEB}  # what health() reads; automation_first defaults to on
LEGACY = ('/workflow', '/ai-builder', '/operations', '/automated')
LEGACY_FILES = ('index.html', 'builder.js', 'import.js', 'live.js', 'ai-builder.html', 'ai-builder.js', 'ai-builder.css',
                'operations.html', 'dashboard.js', 'dashboard.css', 'workflow.js')
LEGACY_POSTS = ('/api/queue', '/api/draft', '/api/preview', '/api/retry', '/api/keywords/update',
                '/api/keywords/extract', '/api/ai-draft', '/api/ai-review', '/api/ai-queue')


class Refused:
    """Cloudflare Access with nobody signed in."""

    def accepts(self, token):
        return False

    def claims(self, token):
        return None


def serve(test, request_handler):
    server = ThreadingHTTPServer(('127.0.0.1', 0), request_handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    test.addCleanup(server.server_close)
    test.addCleanup(server.shutdown)
    return server


def dashboard(test):
    """A real dashboard release on a loopback port, as the supervisor starts one."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    workspace = Workspace(Path(directory.name), code_root=ROOT)
    server = serve(test, handler(workspace, '', 'token'))
    origin = f'http://127.0.0.1:{server.server_port}'
    server.RequestHandlerClass = handler(workspace, origin, 'token', web_origin=WEB, access_verifier=Refused())
    test.addCleanup(server.RequestHandlerClass.stop_imports)
    return server.server_port, origin, workspace


def request(port, path, method='GET', headers=None, body=None):
    """(status, headers, body) of one request; a redirect is not followed."""
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, response.headers, response.read()
    finally:
        connection.close()


class DashboardRoutesTests(unittest.TestCase):
    def setUp(self):
        self.port, self.origin, self.workspace = dashboard(self)

    def test_every_legacy_address_redirects_to_the_dashboard(self):
        for path in (*LEGACY, '/workflow?step=3'):
            with self.subTest(path=path):
                status, headers, body = request(self.port, path)
                self.assertEqual((status, headers['Location'], body), (302, '/', b''))
        # The browser keeps a fragment across a redirect, so the old /workflow#history bookmark opens History.
        status, _, page = request(self.port, '/')
        self.assertEqual(status, 200)
        for marker in (b'/automation.js', b'id="auto-jobs"', b'id="history"', b'href="#history" hidden',
                       b'id="auto-candidates-link"', b'id="ai-form"'):
            self.assertIn(marker, page)
        self.assertNotIn(b'id="candidate"', page)  # the classic builder's form
        self.assertNotIn(b'/builder.js', page)
        # Through the public hostname a redirect is no way around Cloudflare Access: nobody signed in gets nothing.
        status, _, _ = request(self.port, '/workflow', headers={'Host': 'resumeops.tech', 'X-Forwarded-Proto': 'https'})
        self.assertEqual(status, 403)

    def test_the_legacy_pages_scripts_and_routes_are_gone(self):
        (self.workspace.root / 'logs').mkdir(exist_ok=True)
        (self.workspace.root / 'logs' / 'watcher.log').write_text('private log', encoding='utf-8')
        for name in LEGACY_FILES:
            with self.subTest(file=name):
                self.assertFalse((DASHBOARD / name).exists())
                self.assertEqual(request(self.port, '/' + name)[0], 404)
        for path in ('/api/import-progress?id=' + 'a' * 32, '/api/keywords?role=java-developer',
                     '/api/log?name=watcher.log'):
            with self.subTest(path=path):
                self.assertEqual(request(self.port, path)[0], 404)
        sample = (ROOT / 'examples' / 'sample_candidate.json').read_bytes()
        for path in LEGACY_POSTS:
            with self.subTest(path=path):
                status, _, body = request(self.port, path, 'POST', body=sample, headers={
                    'Origin': self.origin, 'X-Dashboard-Token': 'token', 'Content-Type': 'application/json',
                    'X-Resume-Extension': '.txt'})
                self.assertEqual((status, json.loads(body)['error']), (403, 'Request not authorized.'))
        self.assertEqual([path.name for path in self.workspace.inbox.glob('*.json')], [])

    def test_no_setting_chooses_another_homepage(self):
        # RESUMEOPS_AI_FIRST and RESUMEOPS_AUTOMATION_FIRST chose the homepage until December 2026. The supervisor
        # still sets the second one for an older release after a rollback; this code reads neither.
        source = (DASHBOARD / 'resume_dashboard.py').read_text(encoding='utf-8')
        for name in ('RESUMEOPS_AI_FIRST', 'RESUMEOPS_AUTOMATION_FIRST', 'ai_first', 'automation_first', 'index.html'):
            self.assertNotIn(name, source)
        self.assertEqual(resume_dashboard.PAGES['/'], ('automation.html', 'text/html'))
        self.assertEqual(set(LEGACY), set(resume_dashboard.LEGACY_PAGES))
        served = {name for name, _ in resume_dashboard.PAGES.values()} | set(resume_dashboard.APPLY_ASSETS)
        self.assertFalse(served & set(LEGACY_FILES))

    def test_the_candidates_page_offers_the_dashboards_tabs(self):
        # Candidates is the operator's, like History: its header leads to My Resumes and History on the dashboard.
        status, _, page = request(self.port, '/candidates')
        self.assertEqual(status, 200)
        for link in (b'<a href="/">My Resumes</a>', b'<a href="/#history">History</a>'):
            self.assertIn(link, page)

    def test_the_sign_in_page_returns_to_the_dashboard(self):
        script = (DASHBOARD / 'auth.js').read_text(encoding='utf-8')
        self.assertIn("'/auth/renewed?return=dashboard'", script)
        for legacy in ('/workflow', '/ai-builder', '/automated', 'data-ai-builder'):
            self.assertNotIn(legacy, script)


class FormReaderTests(unittest.TestCase):
    def test_the_forms_ai_reading_uses_the_workspaces_current_reader(self):
        # The AI builder's dispatcher looked the reader up on each import; binding workspace.draft when the handler is
        # built instead ran the original reader (Ollama) where the workspace had another, and the form's AI reading
        # failed (dashboard/check_intake.py, December 2026).
        import base64
        import io
        import time
        import zipfile
        port, origin, workspace = dashboard(self)
        calls = []

        def reader(extension, data, report):
            calls.append(extension)
            report('Extracting candidate details with Ollama')
            return {'profile': {'full_name': 'Reader Example', 'email': 'reader@example.com'}, 'source': 'text'}
        workspace.draft = reader
        document = io.BytesIO()
        with zipfile.ZipFile(document, 'w') as archive:
            archive.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/'
                             'wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Reader Example, reader@example.com, '
                             'Java developer' + ' with Spring Boot' * 10 + '</w:t></w:r></w:p></w:body></w:document>')
        session = 'reader-session-' + 'x' * 12
        status, _, body = request(port, '/apply/api/prefill', 'POST', headers={
            'Origin': origin, 'Content-Type': 'application/json'}, body=json.dumps({
                'extension': 'docx', 'session': session,
                'document': base64.b64encode(document.getvalue()).decode()}).encode())
        self.assertEqual(status, 200, body)
        identifier = json.loads(body)['ai']['id']
        for _ in range(100):
            status, _, body = request(port, f'/apply/api/prefill?session={session}&id={identifier}')
            if json.loads(body)['status'] in ('complete', 'error'):
                break
            time.sleep(.05)
        self.assertEqual(json.loads(body)['status'], 'complete', body)
        self.assertEqual(calls, ['.docx'])


class FakeRelease:
    """An older release (kept for a rollback) as the supervisor sees it over HTTP: a dict of routes."""

    def __init__(self, test, routes):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.headers.get('Host', '').startswith('resumeops.tech'):
                    status, mime, body = 403, 'application/json', b'{"error": "denied"}'
                else:
                    status, mime, body = routes.get(urlsplit(self.path).path, (404, 'application/json', b'{}'))
                self.send_response(status)
                self.send_header('Content-Type', mime)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.port = serve(test, Handler).server_port


def page(body):
    return 200, 'text/html', body


AUTOMATED = page(b'<form id="ai-form"></form><section id="auto-jobs"></section><script src="/automation.js"></script>')
CLASSIC = page(b'<form id="candidate"></form><script src="/builder.js"></script>')
SCRIPT = 200, 'text/javascript', b'function ready() {}'
STATUS = 200, 'application/json', json.dumps({'healthy': True, 'jobs': [], 'revisions': []}).encode()
# live-0a2487b and the releases before it: the dashboard at / (with RESUMEOPS_AUTOMATION_FIRST=1) and at /automated,
# the classic builder at /workflow, the AI builder at /ai-builder, and Operations.
OLDER = {'/': AUTOMATED, '/automated': AUTOMATED, '/workflow': CLASSIC, '/ai-builder': page(b'<form id="ai-form">'),
         '/operations': page(b'<button id="submit">'), '/automation.js': SCRIPT,
         '/automation.css': (200, 'text/css', b'.auto-page{}'), '/dashboard.js': SCRIPT,
         '/dashboard.css': (200, 'text/css', b'body{}'), '/ai-builder.js': SCRIPT,
         '/ai-builder.css': (200, 'text/css', b'.ai-layout{}'), '/recovery.js': (200, 'text/javascript', b'indexedDB'),
         '/auth-renewed.js': (200, 'text/javascript', b'BroadcastChannel'), '/builder.js': SCRIPT,
         '/builder.css': (200, 'text/css', b'.masthead{}'), '/api/status': STATUS}


class SupervisorHealthTests(unittest.TestCase):
    def test_the_dashboard_release_passes(self):
        dashboard_supervisor.health(dashboard(self)[0], CONFIG)

    def test_a_release_must_lead_every_legacy_address_to_the_dashboard(self):
        port = dashboard(self)[0]
        real = dashboard_supervisor.probe
        for path in ('/operations', '/automated'):
            with self.subTest(path=path), patch.object(dashboard_supervisor, 'probe', side_effect=lambda port_, route:
                                                       (404, None) if route == path else real(port_, route)):
                with self.assertRaisesRegex(RuntimeError, f'{path}: does not lead to the dashboard'):
                    dashboard_supervisor.health(port, CONFIG)

    def test_a_release_without_the_dashboard_at_the_root_fails(self):
        port = dashboard(self)[0]
        real = dashboard_supervisor.fetch

        def without_history(port_, path, host=None):
            mime, body = real(port_, path, host)
            return (mime, body.replace(b'id="auto-jobs"', b'')) if path == '/' else (mime, body)

        with patch.object(dashboard_supervisor, 'fetch', side_effect=without_history):
            with self.assertRaisesRegex(RuntimeError, 'the dashboard is not the homepage'):
                dashboard_supervisor.health(port, CONFIG)

    def test_an_older_release_still_passes_for_a_rollback(self):
        dashboard_supervisor.health(FakeRelease(self, OLDER).port, CONFIG)
        # Older still: no /automated, no AI builder, no /workflow; the classic builder at /.
        oldest = {path: OLDER[path] for path in ('/dashboard.js', '/dashboard.css', '/builder.js', '/builder.css',
                                                 '/operations', '/api/status')}
        dashboard_supervisor.health(FakeRelease(self, {**oldest, '/': CLASSIC}).port, CONFIG)

    def test_an_older_release_started_without_the_automated_homepage_fails(self):
        # 4-8 Dec 2026: the classic builder at / while the release had the dashboard at /automated.
        port = FakeRelease(self, {**OLDER, '/': CLASSIC}).port
        with self.assertRaisesRegex(RuntimeError, 'classic builder is the homepage'):
            dashboard_supervisor.health(port, CONFIG)
        dashboard_supervisor.health(port, {**CONFIG, 'automation_first': False})  # as such a configuration asked

    def test_an_older_release_with_a_broken_ai_builder_fails(self):
        port = FakeRelease(self, {**OLDER, '/ai-builder.css': (200, 'text/css', b'body{}')}).port
        with self.assertRaisesRegex(RuntimeError, '/ai-builder.css'):
            dashboard_supervisor.health(port, CONFIG)


class SupervisorReleaseTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        patcher = patch.object(dashboard_supervisor, 'HOME', self.home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def folder(self, name, files):
        folder = self.home / 'releases' / name
        folder.mkdir(parents=True)
        for file in files:
            (folder / file).write_text('<script src="/builder.js"></script>' if file == 'index.html' else 'x',
                                       encoding='utf-8')
        return folder

    def test_a_dashboard_release_needs_the_dashboards_files_only(self):
        files = (*dashboard_supervisor.REQUIRED, *dashboard_supervisor.DASHBOARD)
        folder = self.folder('live-new', files)
        self.assertEqual(dashboard_supervisor.release('live-new'), folder)
        self.assertTrue(all((DASHBOARD / file).is_file() for file in files), 'the repository ships every one')
        self.folder('live-broken', [file for file in files if file != 'automation.css'])
        with self.assertRaisesRegex(RuntimeError, 'missing required files: automation.css'):
            dashboard_supervisor.release('live-broken')

    def test_an_older_release_is_still_accepted_for_a_rollback(self):
        files = (*dashboard_supervisor.REQUIRED, *dashboard_supervisor.CLASSIC, 'builder.js', 'builder.css',
                 'operations.html', 'automation.html', 'automation.js', 'automation.css', 'automation_jobs.py')
        folder = self.folder('live-0a2487b', files)
        self.assertEqual(dashboard_supervisor.release('live-0a2487b'), folder)
        self.folder('live-old-broken', [file for file in files if file != 'dashboard.js'])
        with self.assertRaisesRegex(RuntimeError, 'dashboard.js'):
            dashboard_supervisor.release('live-old-broken')


class SupervisorSettingsTests(unittest.TestCase):
    def test_the_ai_builder_setting_is_never_passed_on(self):
        captured = []

        class Popen:
            def __init__(self, arguments, **kwargs):
                captured.append((arguments, kwargs['env']))

        config = {'project_root': str(ROOT), 'tool_paths': [], 'model': 'm', 'web_url': WEB, 'team': 't',
                  'audience': 'a', 'ai_first': True}
        with patch.object(dashboard_supervisor, 'release', return_value=DASHBOARD), \
                patch.object(dashboard_supervisor.subprocess, 'Popen', Popen), \
                patch.dict(dashboard_supervisor.os.environ, {'RESUMEOPS_AI_FIRST': '1'}):
            dashboard_supervisor.spawn('x', 1, config, None)
        [(arguments, environment)] = captured
        self.assertNotIn('RESUMEOPS_AI_FIRST', environment)
        self.assertFalse(any(argument.startswith('--ai') for argument in arguments))
        # An older release (rollback) still needs this to open the dashboard rather than the classic builder.
        self.assertEqual(environment['RESUMEOPS_AUTOMATION_FIRST'], '1')
        self.assertIn('obsolete', ' '.join(dashboard_supervisor.config_problems(config)))


if __name__ == '__main__':
    unittest.main()
