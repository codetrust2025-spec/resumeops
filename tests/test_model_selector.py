"""Model selection with a loopback Ollama stand-in and a disposable workspace."""
import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from resume_bot import __main__ as cli, pipeline
from resume_bot.ollama import Ollama, OllamaUnavailableError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from resume_dashboard import Workspace, handler  # noqa: E402
from test_extraction_recovery import browser_or_skip  # noqa: E402


class ModelSelectorTests(unittest.TestCase):
    def serve(self, request_handler):
        server = ThreadingHTTPServer(('127.0.0.1', 0), request_handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, f'http://127.0.0.1:{server.server_port}'

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.models = [{'name': 'qwen3:8b', 'size': 2 * 1024 ** 3, 'digest': 'b' * 64},
                       {'model': 'qwen2.5:7b', 'size': 1024 ** 3, 'digest': 'a' * 64}, {'name': 'qwen2.5:7b'},
                       {'name': 'remote:latest', 'remote_host': 'https://example.test'}, {'name': 'third:cloud'},
                       {'name': 'llama3:latest', 'size': 1024 ** 3, 'digest': 'c' * 64}]
        self.generated = []
        self.reported_model = None
        self.loaded_model = 'qwen2.5:7b'
        self.available = True
        fixture = self

        class FakeOllama(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, data, status=200):
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def do_GET(self):
                if self.path == '/api/tags':
                    self.reply({'models': fixture.models}, 200 if fixture.available else 503)
                elif self.path == '/api/ps':
                    match = next((item for item in fixture.models
                                  if (item.get('name') or item.get('model')) == fixture.loaded_model), {})
                    self.reply({'models': [{**match, 'name': fixture.loaded_model, 'size_vram': 1024 ** 3}]})
                else:
                    self.reply({}, 404)

            def do_POST(self):
                if self.path == '/api/generate':
                    request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                    fixture.generated.append(request['model'])
                    fixture.loaded_model = fixture.reported_model or request['model']
                    answer = {'resumeops_model_probe': True} if 'resumeops_model_probe' in request['prompt'] else {}
                    self.reply({'response': json.dumps(answer), 'model': fixture.loaded_model},
                               200 if fixture.available else 404)
                else:
                    self.reply({}, 404)

        _, self.ollama_url = self.serve(FakeOllama)
        # The cloud models: never a real API or the operator's keys (tests/test_cloud_models.py covers them with
        # stand-ins).
        self.enterContext(patch.dict('os.environ', {'OLLAMA_URL': self.ollama_url,
                                                   'RESUMEOPS_GPU_GATE': str(self.root / 'gpu'),
                                                   'RESUMEOPS_GROQ_URL': 'http://127.0.0.1:9',
                                                   'RESUMEOPS_OPENROUTER_URL': 'http://127.0.0.1:9',
                                                   'RESUMEOPS_CLOUDFLARE_URL': 'http://127.0.0.1:9'}))
        for variable in ('GROQ_API_KEY', 'OPENROUTER_API_KEY', 'CLOUDFLARE_WORKERS_AI_TOKEN', 'CLOUDFLARE_ACCOUNT_ID',
                         'RESUMEOPS_CLOUD_LEDGER'):
            os.environ.pop(variable, None)
        self.workspace = Workspace(self.root, 'qwen2.5:7b', ROOT)
        server, self.origin = self.serve(BaseHTTPRequestHandler)
        verifier = SimpleNamespace(accepts=lambda token: token == 'member',
                                   claims=lambda token: {'email': 'member@example.test'})
        with patch.dict('os.environ', {'RESUMEOPS_OPERATOR_ACCOUNTS': 'operator@example.test'}):
            server.RequestHandlerClass = handler(self.workspace, self.origin, 'test-token',
                                                 web_origin='https://resume.example.test', access_verifier=verifier)

    def api(self, request=None, headers=None):
        response = Request(self.origin + '/api/ollama-model',
                           data=None if request is None else json.dumps(request).encode(),
                           headers={'Origin': self.origin, 'Content-Type': 'application/json',
                                    'X-Dashboard-Token': 'test-token', **(headers or {})})
        try:
            with urlopen(response) as result:
                return result.status, json.load(result)
        except HTTPError as exc:
            with exc:
                return exc.code, json.load(exc)

    def test_operator_can_persist_an_installed_model_and_reset_when_ollama_is_down(self):
        code, status = self.api()
        self.assertEqual(code, 200)
        self.assertIsNone(status['selected'])
        self.assertEqual(status['default'], 'qwen2.5:7b')
        self.assertEqual(status['installed'], ['llama3:latest', 'qwen2.5:7b', 'qwen3:8b'])
        self.assertEqual(status['models'][2], {'name': 'qwen3:8b', 'size': 2 * 1024 ** 3, 'digest': 'b' * 64,
                                              'parameters': None, 'quantization': None})
        self.assertEqual(status['allowed'][:2], ['qwen2.5:7b', 'gemma4:26b-a4b-it-qat'])
        self.assertEqual(len(status['allowed']), 19)  # the 11 Ollama models and the 8 free cloud models
        self.assertEqual(status['allowed'][11], 'groq/openai/gpt-oss-120b')
        listed = {item['name']: item for item in status['catalog']['models']}
        self.assertEqual(len(listed), 19)
        self.assertEqual((listed['groq/openai/gpt-oss-120b']['installed'], listed['groq/openai/gpt-oss-120b']['server']),
                         (False, 'groq'))
        self.assertTrue(listed['qwen3:8b']['installed'])
        self.assertFalse(listed['gemma4:31b-it-qat']['installed'])
        self.assertEqual(listed['gemma4:31b-it-qat']['download_bytes'], 18851736234)
        self.assertTrue(listed['qwen2.5:7b']['default'])
        self.assertNotIn('llama3:latest', listed)
        self.assertEqual(status['loaded'][0]['size_vram'], 1024 ** 3)
        self.assertEqual(self.api({'model': 'qwen3:8b'}, {'X-Dashboard-Token': 'invalid'})[0], 403)
        self.assertEqual(self.api({'model': 'qwen3:8b'}, {'Origin': 'https://other.example.test'})[0], 403)
        member = {'Host': 'resume.example.test', 'Cf-Access-Jwt-Assertion': 'member',
                  'Origin': 'https://resume.example.test'}
        self.assertEqual(self.api(headers=member)[0], 403)
        self.assertEqual(self.api({'model': 'qwen3:8b'}, member)[0], 403)
        self.assertEqual(self.api({'model': 'qwen3:8b'}), (200, {'selected': 'qwen3:8b'}))
        restarted = Workspace(self.root, 'qwen2.5:7b', ROOT)
        self.assertEqual(restarted.model, 'qwen3:8b')
        for rejected in ({}, {'model': 3}, {'model': 'unknown'}, {'model': 'remote:latest'},
                         {'model': 'llama3:latest'}, {'model': 'gemma4:31b-it-qat'},
                         {'model': 'groq/openai/gpt-oss-120b'},  # no GROQ_API_KEY
                         {'model': 'cloudflare/gemma-4-26b-a4b-it'},  # no Cloudflare token
                         {'model': 'openrouter/z-ai/glm-5.3:free'}):  # fictional test candidates only
            with self.subTest(rejected=rejected):
                self.assertEqual(self.api(rejected)[0], 400)
                self.assertEqual(restarted.model, 'qwen3:8b')
        self.available = False
        self.assertIsNone(self.api()[1]['installed'])
        self.assertEqual(self.api({'model': 'qwen2.5:7b'})[0], 503)
        self.assertEqual(restarted.model, 'qwen3:8b')
        self.assertEqual(self.api({'model': None}), (200, {'selected': None}))
        self.assertEqual(restarted.model, 'qwen2.5:7b')

    def test_invalid_config_and_model_failures_do_not_fall_back(self):
        self.workspace.model_settings.path.write_text('broken', encoding='utf-8')
        self.assertIn('Cannot read', self.api()[1]['selection_error'])
        with self.assertRaises(OllamaUnavailableError):
            self.workspace.ai()
        self.assertEqual(self.api({'model': 'qwen3:8b'})[0], 200)
        self.reported_model = 'qwen2.5:7b'
        with self.assertRaisesRegex(OllamaUnavailableError, 'different model'):
            self.workspace.ai().generate('Synthetic request.')
        self.available = False
        with self.assertRaisesRegex(OllamaUnavailableError, 'qwen3:8b is unavailable'):
            self.workspace.ai().generate('Synthetic request.')
        self.assertEqual(self.generated, ['qwen3:8b', 'qwen3:8b'])

    def test_host_probe_requires_two_persisted_gpu_backed_models(self):
        from ci.check_ollama_models_live import verify_switching

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        evidence = verify_switching(root, ['qwen2.5:7b', 'qwen3:8b'], self.ollama_url)
        self.assertEqual([item['model'] for item in evidence], ['qwen2.5:7b', 'qwen3:8b'])
        self.assertTrue(all(item['persisted'] and item['vram_bytes'] > 0 for item in evidence))
        self.assertIsNone(self.workspace.model_settings.selected())

    def test_import_migration_preserves_legacy_data_and_resumes_with_its_model(self):
        from durable_imports import DurableImports

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with closing(sqlite3.connect(root / '.resumeops-imports.sqlite3')) as db, db:
            db.execute('''CREATE TABLE imports (
                owner TEXT,id TEXT,extension TEXT,digest TEXT,document BLOB,status TEXT,stage TEXT,
                created REAL,started REAL,activity REAL,metrics TEXT,result TEXT,PRIMARY KEY(owner,id))''')
            db.execute("INSERT INTO imports(owner,id,extension,digest,document,status) VALUES (?,?,?,?,?,'queued')",
                       ('owner', 'old', '.txt', 'old-hash', b'Synthetic evidence'))

        def draft(extension, document, report, *, model):
            self.assertEqual((extension, document, model), ('.txt', b'Synthetic evidence', 'qwen3:8b'))
            return {'profile': {'full_name': 'Synthetic Example'}}

        imports = DurableImports(root, draft)
        with closing(imports.connection()) as db, db:
            old = db.execute("SELECT digest,document,ai_model FROM imports WHERE id='old'").fetchone()
            self.assertEqual(tuple(old), ('old-hash', b'Synthetic evidence', None))
            db.execute("UPDATE imports SET ai_model='qwen3:8b' WHERE id='old'")
            interrupted = db.execute("SELECT * FROM imports WHERE id='old'").fetchone()
        imports.process(interrupted)
        self.assertEqual(imports.get('owner', 'old')['ai_model'], 'qwen3:8b')

    def test_automation_tracks_pinned_model_and_retains_job_on_service_failure(self):
        from automation_jobs import AutomationJobs

        jobs = AutomationJobs(self.workspace)
        payload = json.dumps({'role': 'frontend-developer'})
        checkpoints = json.dumps({'source': 'Synthetic evidence only'})
        with closing(jobs.connection()) as db, db:
            db.execute('INSERT INTO automation(owner,id,payload,checkpoints,created,updated) VALUES (?,?,?,?,1,1)',
                       ('owner', 'job', payload, checkpoints))

        def row():
            with closing(jobs.connection()) as db:
                return db.execute('SELECT * FROM automation WHERE owner=? AND id=?', ('owner', 'job')).fetchone()

        seen = []

        def extract(source, ai, *args, **kwargs):
            seen.append(ai.model)
            raise OllamaUnavailableError(f'Ollama could not run {ai.model}.')

        self.assertEqual(self.api({'model': 'qwen3:8b'})[0], 200)
        with patch('resume_bot.automation.source_profile', side_effect=extract):
            jobs._prepare(row())
            self.assertEqual(self.api({'model': 'qwen2.5:7b'})[0], 200)
            jobs._prepare(row())
        self.assertEqual(seen, ['qwen3:8b', 'qwen3:8b'])
        self.assertEqual((row()['payload'], row()['checkpoints']), (payload, checkpoints))
        status = jobs.list('owner')[0]
        self.assertEqual((status['ai_model'], status['status']), ('qwen3:8b', 'retrying'))
        self.assertIn('qwen3:8b', status['error'])

    def test_running_watcher_pins_each_model_without_reprocessing_completed_jobs(self):
        args = SimpleNamespace(inbox=self.workspace.inbox, output=self.workspace.output,
                               no_polish=False, overleaf=False, browser_profile=None,
                               once=True, interval=30, max_pages=2)
        self.workspace.private_inbox.mkdir()
        self.assertEqual(self.api({'model': 'qwen3:8b'})[0], 200)

        def build(candidate, output, *, ai, polish_enabled, **kwargs):
            if polish_enabled:
                ai.generate('Test routing only.')
            if candidate.name == 'a.json':
                self.assertEqual(self.api({'model': 'qwen2.5:7b'})[0], 200)
                ai.generate('A second step in the same job.')
            built = output / candidate.stem
            built.mkdir(parents=True)
            for artifact in pipeline.ARTIFACTS:
                (built / artifact).touch()
            return {'source_sha256': pipeline._source_digest(candidate), 'output': str(built),
                    'model': ai.model if polish_enabled else 'disabled'}

        for path in (self.workspace.inbox / 'a.json', self.workspace.inbox / 'b.json',
                     self.workspace.private_inbox / 'c.json'):
            path.write_text('{}', encoding='utf-8')
        with patch.object(pipeline, 'process', side_effect=build) as process:
            launch_model = Ollama('qwen2.5:7b', self.ollama_url)
            first_scan = cli.watch(args, launch_model)
            self.assertEqual([job['status'] for job in first_scan.values()], ['ok', 'ok'])
            self.assertEqual(self.generated, ['qwen3:8b', 'qwen3:8b', 'qwen2.5:7b'])
            self.assertEqual([job['ai_model'] for job in first_scan.values()], ['qwen3:8b', 'qwen2.5:7b'])
            self.assertEqual(self.api({'model': 'qwen3:8b'})[0], 200)
            self.assertEqual(cli.watch(args, launch_model), first_scan)
            self.assertEqual(process.call_count, 3)

    def post(self, path, body):
        request = Request(self.origin + path, data=json.dumps(body).encode(),
                          headers={'Origin': self.origin, 'Content-Type': 'application/json',
                                   'X-Dashboard-Token': 'test-token'})
        try:
            with urlopen(request) as result:
                return result.status, json.load(result)
        except HTTPError as exc:
            with exc:
                return exc.code, json.load(exc)

    def test_ai_edit_preview_is_prepared_in_the_background_for_slow_models(self):
        import time
        from automation_jobs import AutomationJobs

        release = threading.Event()

        def preview(jobs, owner, message='', identifier=None, jd=''):
            release.wait(10)
            return {'id': 'a' * 64, 'edits': [{'path': 'objective'}], 'ai_model': 'qwen3:8b', 'message': message}

        with patch.object(AutomationJobs, 'edit_preview', preview):
            code, started = self.post('/api/automation/edit-preview', {'message': 'Fix my title', 'async': True})
            self.assertEqual((code, started['status'], started['model']), (202, 'running', 'qwen2.5:7b'))
            code, running = self.post('/api/automation/edit-preview', {'operation': started['operation']})
            self.assertEqual((code, running['status']), (202, 'running'))
            release.set()
            for _ in range(100):
                code, result = self.post('/api/automation/edit-preview', {'operation': started['operation']})
                if code != 202:
                    break
                time.sleep(0.05)
        self.assertEqual((code, result['ai_model'], result['message']), (200, 'qwen3:8b', 'Fix my title'))
        self.assertEqual(self.post('/api/automation/edit-preview', {'operation': started['operation']})[0], 404)
        self.assertEqual(self.post('/api/automation/edit-preview', {'operation': 'not-hex'})[0], 400)

    def test_jobs_keep_the_model_selected_when_they_were_submitted(self):
        from automation_jobs import AutomationJobs

        jobs = AutomationJobs(self.workspace)
        self.assertEqual(self.api({'model': 'qwen3:8b'})[0], 200)
        with closing(jobs.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            first = jobs.insert(db, 'owner', {'role': 'Java Backend Developer', 'consent': 1, 'n': 1})
        self.assertEqual(self.api({'model': 'qwen2.5:7b'})[0], 200)
        with closing(jobs.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            second = jobs.insert(db, 'owner', {'role': 'Java Backend Developer', 'consent': 1, 'n': 2})
            models = dict(db.execute('SELECT id, ai_model FROM automation').fetchall())
        self.assertEqual((models[first], models[second]), ('qwen3:8b', 'qwen2.5:7b'))

    def test_operator_chooses_a_model_on_create_resume_and_candidates(self):
        from playwright.sync_api import expect

        playwright, browser = browser_or_skip(self)
        self.addCleanup(playwright.stop)
        self.addCleanup(browser.close)
        for width, height in ((1280, 900), (390, 850)):
            page = browser.new_page(viewport={'width': width, 'height': height})
            page.goto(self.origin + '/')
            picker = page.locator('#auto-model')
            select = picker.get_by_label('AI model')
            status = picker.get_by_role('status')
            expect(status).to_have_text('New resumes use qwen2.5:7b.')
            expect(select.locator('option')).to_have_count(19)
            labels = select.locator('option').all_text_contents()
            self.assertEqual(labels, [
                'Qwen2.5 7B · 1.1 GB', 'Qwen3 8B · 2.1 GB',
                'Granite 4.1 8B · 5.3 GB', 'Qwen3.5 9B · 6.6 GB',
                'Phi-4 14B · 9.1 GB', 'Qwen3 14B · 9.3 GB',
                'Mistral 3.2 24B · 15 GB', 'Gemma 4 26B · 16 GB',
                'Qwen3.6 27B · 17 GB', 'Qwen3 30B · 19 GB', 'Gemma 4 31B · 19 GB',
                'GPT-OSS 120B (Groq, free) · no API key', 'Qwen 3.8 27B (Groq, free) · no API key',
                'Gemma 4 26B (Cloudflare, free) · no API key', 'GLM 4.7 Flash (Cloudflare, free) · no API key',
                'GLM 5.3 (OpenRouter, tests) · fictional tests only',
                'Nemotron 3 Ultra (OpenRouter, tests) · fictional tests only',
                'Nemotron 3.5 Super VL (OpenRouter, tests) · fictional tests only',
                'Nemotron 3.5 Lightning (OpenRouter, tests) · fictional tests only',
            ])
            expect(select.locator('option[value="gemma4:31b-it-qat"]')).to_be_disabled()
            expect(select.locator('option[value="groq/openai/gpt-oss-120b"]')).to_be_disabled()
            expect(select.locator('option[value="openrouter/z-ai/glm-5.3:free"]')).to_be_disabled()
            # One compact row; the details open over the page (nothing below it moves) and stay inside the window.
            height = picker.evaluate('node => node.getBoundingClientRect().height')
            self.assertLessEqual(height, 56 if width < 560 else 46)
            panel = picker.get_by_role('region', name='Selected model details')
            expect(panel).to_be_hidden()
            below = page.evaluate("document.querySelector('.auto-choice').getBoundingClientRect().top")
            picker.get_by_role('button', name='Model information').click()
            expect(panel).to_be_visible()
            expect(panel.locator('.rm-model-card')).to_contain_text('Installed')
            expect(panel).to_contain_text('New resumes use qwen2.5:7b.')
            box = panel.bounding_box()
            self.assertGreaterEqual(box['x'], 0)
            self.assertLessEqual(box['x'] + box['width'], width)
            self.assertEqual(page.evaluate("document.querySelector('.auto-choice').getBoundingClientRect().top"), below)
            page.keyboard.press('Escape')
            expect(panel).to_be_hidden()
            expect(picker.get_by_role('button', name='Model information')).to_be_focused()
            select.select_option('qwen3:8b')
            expect(status).to_have_text('Saved. New resumes use qwen3:8b.')
            expect(status).to_be_visible()
            expect(picker.locator('.rm-model-card code')).to_have_text('qwen3:8b')
            self.assertEqual(picker.evaluate('node => node.getBoundingClientRect().height'), height)
            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
            page.goto(self.origin + '/candidates')
            other = page.locator('#cd-model')
            expect(other.get_by_label('AI model')).to_have_value('qwen3:8b')
            if width < 560:
                # On a phone the choice is a full-width row above the queue line (17 Dec 2026: the queue row did
                # not wrap below 760 px, so the select shrank to its first letter and the queue text to one word).
                sizes = page.evaluate("""() => ({
                    select: document.querySelector('#cd-model select').getBoundingClientRect().width,
                    state: document.querySelector('#cd-queue-state').getBoundingClientRect().width})""")
                self.assertGreaterEqual(sizes['select'], 200)
                self.assertGreaterEqual(sizes['state'], 120)
            other.get_by_label('AI model').select_option('qwen2.5:7b')
            expect(other.get_by_role('status')).to_have_text('Saved. New resumes use qwen2.5:7b.')
            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
            page.close()
        self.assertEqual(Workspace(self.root, 'qwen2.5:7b', ROOT).model, 'qwen2.5:7b')

    def test_a_cloud_model_shows_its_free_limits_usage_and_where_requests_go_past_them(self):
        from playwright.sync_api import expect
        from resume_bot import cloud

        os.environ['GROQ_API_KEY'] = 'gsk_fictional0123456789'  # restored by setUp's patch.dict
        ledger = cloud.Ledger(self.root)
        spec, groq = cloud.SPECS['groq/openai/gpt-oss-120b'], cloud.PROVIDERS['groq']
        pool = groq.pool(spec, groq.credentials())
        ledger.save_plan('groq', cloud.fingerprint('groq', 'gsk_fictional0123456789'), True, limit_requests=100,
                         limit_tokens=8000)
        for job in ('job-a', 'job-a', 'job-b'):
            ledger.record(spec, pool, 'ok', job=job,
                          usage={'prompt_tokens': 2000, 'completion_tokens': 500, 'total_tokens': 2500},
                          reported=groq.parse({'x-ratelimit-limit-requests': '100',
                                               'x-ratelimit-remaining-requests': '61',
                                               'x-ratelimit-limit-tokens': '8000',
                                               'x-ratelimit-remaining-tokens': '5500'}))
        ledger.record(spec, pool, 'fallback', job='job-b', detail='GPT-OSS 120B reached a free daily limit.')
        self.assertEqual(self.api({'model': spec.name})[0], 200)
        playwright, browser = browser_or_skip(self)
        self.addCleanup(playwright.stop)
        self.addCleanup(browser.close)
        for width in (1280, 390):
            page = browser.new_page(viewport={'width': width, 'height': 900})
            page.goto(self.origin + '/')
            picker = page.locator('#auto-model')
            expect(picker.get_by_role('status')).to_have_text('New resumes use groq/openai/gpt-oss-120b.')
            expect(picker.get_by_label('AI model')).to_have_value(spec.name)
            picker.get_by_role('button', name='Model information').click()
            card = picker.locator('.rm-model-card')
            expect(card).to_contain_text('API key set')
            expect(card).to_contain_text('Groq cloud · free plan')
            expect(card).to_contain_text('10 requests and 8,000 tokens a minute; 100 requests and 200,000 tokens a day')
            expect(card).to_contain_text('checked before every request')
            expect(card).to_contain_text('3 requests · 7,500 tokens · 2 resumes · 1 moved on')
            expect(card).to_contain_text('61 requests · about 192,500 tokens')
            expect(card).to_contain_text('Requests move to Qwen 3.8 27B (Groq, free) (about 7 resumes left), then '
                                         'Gemma 4 26B (Cloudflare, free) (no key), then GLM 4.7 Flash (Cloudflare, '
                                         'free) (no key), then qwen2.5:7b')
            expect(card).to_contain_text('uploaded resumes are read on this laptop')
            self.assertNotIn('gsk_', page.content())
            box = picker.get_by_role('region', name='Selected model details').bounding_box()
            self.assertLessEqual(box['x'] + box['width'], width)
            page.close()
