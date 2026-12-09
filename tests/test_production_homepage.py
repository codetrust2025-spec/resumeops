"""Production's homepage, operator access and data visibility.

After the 3 Dec 2026 laptop reset, dashboard-config.json was rebuilt without "automation_first" and with no
"operator_accounts". From 4 to 8 Dec, resumeops.tech opened the classic nine-step builder instead of the automated
dashboard (My Resumes, still at /automated). Nobody saw the Candidates tab or the shared History, and every deploy
passed. These tests pin the production defaults and the checks that now refuse that state. Since the consolidation
(tests/test_one_dashboard.py) a release has only the dashboard; the setting still matters for a rollback to an older
release.
"""
import hashlib
import io
import json
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'dashboard'))
import dashboard_supervisor  # noqa: E402
from automation_jobs import AutomationJobs  # noqa: E402
from resume_bot.automation import CONSENT_VERSION  # noqa: E402
from resume_dashboard import Workspace, handler  # noqa: E402

TEMPLATE = ROOT / 'deploy' / 'dashboard-config.template.json'
WEB = 'https://resumeops.test'
OPERATOR = 'admin@example.com'
MEMBER = 'member@example.com'
# The configuration rebuilt on 4 Dec 2026 (dashboard-config.json.bak-20261207-before-operator): these keys only.
RESET_CONFIG = {'project_root': str(ROOT), 'tool_paths': [], 'model': 'qwen2.5:7b', 'web_url': 'https://resumeops.tech',
                'team': 'example-team', 'audience': 'a' * 64}


def production_config(**changes):
    """The template with its three placeholders filled in, as dashboard-config.json is on the laptop. The project root
    is this checkout: spawn() refuses one without resume_bot, and the laptop's path does not exist on the CI runner."""
    config = json.loads(TEMPLATE.read_text(encoding='utf-8'))
    config.update(project_root=str(ROOT), team='example-team', audience='0123456789abcdef' * 4,
                  operator_accounts=[OPERATOR])
    config.update(changes)
    return config


def owner(email):
    """The My Resumes owner of a signed-in account (DashboardHandler.session_owner)."""
    return hashlib.sha256((WEB + '\0' + email).encode('utf-8')).hexdigest()


class Access:
    """Cloudflare Access: a token is accepted when it is a signed-in account's email."""

    def accepts(self, token):
        return token in (OPERATOR, MEMBER)

    def claims(self, token):
        return {'email': token, 'exp': time.time() + 3600} if self.accepts(token) else None


class Dashboard:
    """A real dashboard on a loopback port, started the way the supervisor starts a release."""

    def __init__(self, test, operators=OPERATOR):
        directory = tempfile.TemporaryDirectory()
        test.addCleanup(directory.cleanup)
        self.workspace = Workspace(Path(directory.name), code_root=ROOT)
        (self.workspace.root / '.resumeops-queue-paused').write_text('{}', encoding='utf-8')  # nothing is prepared
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.workspace, '', 'token'))
        self.origin = f'http://127.0.0.1:{self.server.server_port}'
        # The handler reads the operator accounts from the environment the supervisor's spawn() sets.
        with patch.dict('os.environ', {'RESUMEOPS_OPERATOR_ACCOUNTS': operators}):
            self.server.RequestHandlerClass = handler(self.workspace, self.origin, 'token', web_origin=WEB,
                                                      access_verifier=Access())
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.RequestHandlerClass.stop_imports)
        test.addCleanup(self.server.server_close)
        test.addCleanup(self.server.shutdown)
        self.port = self.server.server_port

    def call(self, path, account=None):
        """GET through the public hostname, as Cloudflare forwards it; signed in as ``account`` when given. A redirect
        is followed, as a browser does."""
        headers = {'Host': 'resumeops.test', 'X-Forwarded-Proto': 'https'}
        if account:
            headers['Cf-Access-Jwt-Assertion'] = account
        try:
            with urlopen(Request(self.origin + path, headers=headers), timeout=30) as response:
                return response.status, response.read()
        except HTTPError as error:
            return error.code, error.read()


class ConfigurationTests(unittest.TestCase):
    def spawn_environment(self, config):
        captured = []

        class Popen:
            def __init__(self, arguments, **kwargs):
                captured.append(kwargs['env'])

        with patch.object(dashboard_supervisor, 'release', return_value=ROOT / 'dashboard'), \
                patch.object(dashboard_supervisor.subprocess, 'Popen', Popen), \
                patch.dict(dashboard_supervisor.os.environ, {}, clear=False):
            dashboard_supervisor.os.environ.pop('RESUMEOPS_AUTOMATION_FIRST', None)
            dashboard_supervisor.spawn('x', 1, config, None)
        return captured[0]

    def test_the_automated_dashboard_is_the_homepage_unless_the_configuration_turns_it_off(self):
        # The reset configuration had no "automation_first": that must no longer open the classic builder.
        self.assertEqual(self.spawn_environment(RESET_CONFIG)['RESUMEOPS_AUTOMATION_FIRST'], '1')
        self.assertEqual(self.spawn_environment(production_config())['RESUMEOPS_AUTOMATION_FIRST'], '1')
        self.assertNotIn('RESUMEOPS_AUTOMATION_FIRST',
                         self.spawn_environment({**RESET_CONFIG, 'automation_first': False}))

    def test_the_operator_accounts_reach_the_dashboard(self):
        environment = self.spawn_environment(production_config())
        self.assertEqual(environment['RESUMEOPS_OPERATOR_ACCOUNTS'], OPERATOR)

    def test_the_template_names_every_setting_and_holds_no_secret(self):
        template = json.loads(TEMPLATE.read_text(encoding='utf-8'))
        self.assertLessEqual(set(dashboard_supervisor.REQUIRED_CONFIG), set(template))
        self.assertIs(template['automation_first'], True)
        self.assertEqual(template['web_url'], 'https://resumeops.tech')
        # The Access team, audience and administrator stay out of the repository: a copied template that still holds
        # its placeholders is refused, so it can never be deployed as it is.
        problems = ' '.join(dashboard_supervisor.config_problems(template))
        for key in ('"team"', '"audience"', '"operator_accounts"'):
            self.assertIn(key, problems)
        self.assertEqual(dashboard_supervisor.config_problems(production_config()), [])

    def test_the_configuration_left_by_the_reset_is_refused(self):
        problems = dashboard_supervisor.config_problems(RESET_CONFIG)
        self.assertEqual(problems, ['"operator_accounts" is missing'])
        for change, expected in (({'operator_accounts': []}, 'operator_accounts'),
                                 ({'operator_accounts': ['not an email']}, 'operator_accounts'),
                                 ({'automation_first': False}, 'classic builder'),
                                 ({'automation_first': 'true'}, 'true or false'),
                                 ({'ai_first': True}, 'obsolete'),
                                 ({'web_url': 'https://resumeops.tech/automated'}, 'no path'),
                                 ({'audience': 'aud'}, 'AUD tag')):
            with self.subTest(change=change):
                self.assertIn(expected, ' '.join(dashboard_supervisor.config_problems(production_config(**change))))


class LoadedConfigurationTests(unittest.TestCase):
    """The supervisor reads dashboard-config.json only when it starts: `config` and `check` fail until it runs with
    the file as it is now (the 7 Dec 2026 operator change was not in effect for 14 hours)."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        (self.home / 'logs').mkdir()
        self.config = self.home / 'dashboard-config.json'
        for name, value in (('HOME', self.home), ('CONFIG', self.config), ('LOGS', self.home / 'logs'),
                            ('LOADED', self.home / 'supervisor-state.json')):
            patcher = patch.object(dashboard_supervisor, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(dashboard_supervisor.logging, 'basicConfig')  # no log file left open in the test
        patcher.start()
        self.addCleanup(patcher.stop)
        self.served = []
        patcher = patch.object(dashboard_supervisor, 'service', lambda *args: self.served.append(args))
        patcher.start()
        self.addCleanup(patcher.stop)

    def supervisor(self, *arguments):
        with patch.object(sys, 'argv', ['dashboard_supervisor.py', *arguments]), redirect_stdout(io.StringIO()):
            dashboard_supervisor.main()

    def test_config_passes_only_while_the_running_supervisor_uses_the_file(self):
        self.config.write_text(json.dumps(production_config()), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'has not reported the configuration it loaded'):
            self.supervisor('config')
        self.supervisor('run')  # the supervisor records what it loaded, then serves
        self.assertEqual(len(self.served), 1)
        loaded = json.loads((self.home / 'supervisor-state.json').read_text(encoding='utf-8'))
        self.assertEqual((loaded['automation_first'], loaded['operators']), (True, 1))
        self.supervisor('config')
        self.config.write_text(json.dumps(production_config(operator_accounts=[OPERATOR, MEMBER])), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'changed after the supervisor started'):
            self.supervisor('config')

    def test_an_incomplete_configuration_keeps_the_site_up_but_fails_every_check(self):
        self.config.write_text(json.dumps(RESET_CONFIG), encoding='utf-8')
        with self.assertLogs(level='ERROR') as logged:
            self.supervisor('run')
        self.assertEqual(len(self.served), 1)
        self.assertIn('"operator_accounts" is missing', ' '.join(logged.output))
        for command in ('config', 'check'):
            with self.subTest(command=command), self.assertRaisesRegex(RuntimeError, '"operator_accounts" is missing'):
                self.supervisor(command)
        # A release is never verified on it either (Install-ResumeOpsBoot.ps1 and the release pipeline verify first).
        with self.assertRaisesRegex(RuntimeError, '"operator_accounts" is missing'):
            self.supervisor('verify', 'live-x', '--port', '18765')


class HomepageHealthTests(unittest.TestCase):
    # Older releases (the classic builder at /, a rollback target) are covered in tests/test_one_dashboard.py.
    def test_the_dashboard_passes_the_supervisors_health_check(self):
        dashboard_supervisor.health(Dashboard(self).port, production_config())


class DataVisibilityTests(unittest.TestCase):
    def test_the_operator_opens_the_automated_dashboard_with_the_candidates_tab(self):
        dashboard = Dashboard(self)
        status, page = dashboard.call('/', OPERATOR)
        self.assertEqual(status, 200)
        self.assertEqual(page, dashboard.call('/automated', OPERATOR)[1])  # the dashboard's old second address
        for marker in (b'/automation.js', b'My Resumes', b'id="auto-candidates-link"'):
            self.assertIn(marker, page)
        self.assertNotIn(b'id="candidate"', page)  # the classic builder's form
        # automation.js shows the Candidates tab when this answers: the operator only.
        status, body = dashboard.call('/api/intake/summary', OPERATOR)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)['not_started'], 0)
        self.assertEqual(dashboard.call('/candidates', OPERATOR)[0], 200)
        self.assertEqual(dashboard.call('/api/intake/summary', MEMBER)[0], 404)
        self.assertEqual(dashboard.call('/candidates', MEMBER)[0], 403)
        self.assertEqual(dashboard.call('/api/intake/summary')[0], 403)
        self.assertEqual(dashboard.call('/')[0], 403)

    def test_the_session_names_the_signed_in_account_and_whether_it_is_an_operator(self):
        # 9 Dec 2026: resumeops.tech showed My Resumes only. The browser's Access session was the former administrator
        # address, which is (rightly) not an operator, and nothing on the page said which account was signed in.
        dashboard = Dashboard(self)
        for account, operator in ((OPERATOR, True), (MEMBER, False)):
            with self.subTest(account=account):
                status, body = dashboard.call('/api/session', account)
                session = json.loads(body)
                self.assertEqual((status, session['account'], session['operator']), (200, account, operator))
                self.assertEqual(session['owner'], owner(account))
        session = json.loads(Dashboard(self, operators='').call('/api/session', OPERATOR)[1])
        self.assertIs(session['operator'], False)
        self.assertEqual(dashboard.call('/api/session')[0], 403)

    def test_without_operator_accounts_nobody_sees_candidates_or_history(self):
        # 4-7 Dec 2026: the rebuilt configuration had no operator_accounts.
        dashboard = Dashboard(self, operators='')
        self.assertEqual(dashboard.call('/api/intake/summary', OPERATOR)[0], 404)
        self.assertEqual(dashboard.call('/candidates', OPERATOR)[0], 403)

    def test_the_shared_history_is_visible_to_the_operator_only(self):
        dashboard = Dashboard(self)
        folder = dashboard.workspace.output / 'Asha_Example' / 'resume-20261203-101600'
        folder.mkdir(parents=True)
        (folder / 'result.json').write_text(json.dumps({'candidate': 'Asha Example (fictional)', 'model': 'qwen2.5:7b',
                                                        'pdf_checks': {'pages': 1}}), encoding='utf-8')
        (folder / 'resume.pdf').write_bytes(b'%PDF-1.5\n')
        key = 'Asha_Example/resume-20261203-101600'
        status, body = dashboard.call('/api/status', OPERATOR)
        self.assertEqual(status, 200)
        self.assertEqual([revision['key'] for revision in json.loads(body)['revisions']], [key])
        status, body = dashboard.call('/api/status', MEMBER)
        self.assertEqual((status, json.loads(body)['revisions']), (200, []))
        self.assertEqual(dashboard.call(f'/api/artifact?key={key}&name=resume.pdf', OPERATOR)[0], 200)
        self.assertEqual(dashboard.call(f'/api/artifact?key={key}&name=resume.pdf', MEMBER)[0], 404)

    def test_my_resumes_lists_each_signed_in_accounts_own_resumes(self):
        dashboard = Dashboard(self)
        jobs = AutomationJobs(dashboard.workspace)
        with patch.object(jobs, 'start'):
            identifier = jobs.enqueue(owner(OPERATOR), {
                'consent': CONSENT_VERSION, 'role': 'Angular Developer',
                'candidate': {'full_name': 'Arun Kumar (fictional)', 'phone': '+91 9000000000'}})
        status, body = dashboard.call('/api/automation', OPERATOR)
        self.assertEqual(status, 200)
        self.assertEqual([job['id'] for job in json.loads(body)['jobs']], [identifier])
        status, body = dashboard.call('/api/automation', MEMBER)
        self.assertEqual((status, json.loads(body)['jobs']), (200, []))
        self.assertEqual(dashboard.call('/api/automation')[0], 403)


if __name__ == '__main__':
    unittest.main()
