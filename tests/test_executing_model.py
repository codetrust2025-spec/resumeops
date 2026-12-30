"""The model shown for a resume is the one that ran (21 Dec 2026).

My Resumes showed granite4.1:8b while "ollama ps" listed only qwen2.5:7b. Both were right: granite ran on the ResumeOps
Ollama server (127.0.0.1:11440), and "ollama ps" asks only the shared one (11434), where another program kept qwen2.5:7b
loaded. Nothing on the page said so: it named the chosen model, not the one Ollama reported, and never the server.
Every candidate, job and Ollama server here is a stand-in."""
import json
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from resume_bot import __main__ as cli, pipeline
from resume_bot import model_runtime as rt
from resume_bot.execution import Execution, observe, stage
from resume_bot.model_settings import ModelSettings
from resume_bot.ollama import Ollama, OllamaUnavailableError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
sys.path.insert(0, str(ROOT / 'tests'))
import test_dashboard_layout as layout  # noqa: E402
from test_dashboard_layout import fake_jobs  # noqa: E402
from test_extraction_recovery import browser_or_skip  # noqa: E402

ECHO = object()


class Server:
    """An Ollama stand-in whose answers name ``reports``: the requested model (ECHO), another one, or none (None)."""

    def __init__(self, test, reports=ECHO, loaded=()):
        self.reports, self.loaded, self.requested = reports, list(loaded), []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, *items):
                self.send_response(200)
                self.end_headers()
                for item in items:
                    self.wfile.write(json.dumps(item).encode() + b'\n')

            def do_GET(self):
                self.reply({'models': [{'name': name, 'size': 100, 'size_vram': 25} for name in fake.loaded]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                fake.requested.append(body['model'])
                name = body['model'] if fake.reports is ECHO else fake.reports
                named = {} if name is None else {'model': name}
                final = {**named, 'done': True, 'eval_duration': 7, 'prompt_eval_duration': 2}
                if body['stream']:
                    self.reply({**named, 'response': '{"ok": true}', 'done': False}, {**final, 'response': ''})
                else:
                    self.reply({**final, 'response': '{"ok": true}'})

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.server_close)
        test.addCleanup(self.server.shutdown)
        self.address = f'127.0.0.1:{self.server.server_port}'
        self.url = 'http://' + self.address


class ExecutingModel(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict('os.environ', {'RESUMEOPS_GPU_GATE': str(self.root / 'gpu')}))

    def run_step(self, server, on_progress=None):
        execution = Execution()
        try:
            with observe(execution):
                stage('ranking')
                Ollama('granite4.1:8b', server.url).generate('Fictional prompt.', on_progress=on_progress)
        finally:
            self.model = execution.events[0]['models']['granite4.1:8b']

    def test_the_record_keeps_the_model_and_server_that_answered(self):
        for on_progress in (None, lambda item: None):
            server = Server(self)
            with self.subTest(streaming=on_progress is not None):
                self.run_step(server, on_progress)
                self.assertEqual((self.model['executed'], self.model['confirmed'], self.model['requests'],
                                  self.model['server']), ('granite4.1:8b', 1, 1, server.address))

    def test_another_models_answer_is_refused_and_never_retried_elsewhere(self):
        for on_progress in (None, lambda item: None):
            server = Server(self, reports='qwen2.5:7b')
            with self.subTest(streaming=on_progress is not None):
                with self.assertRaisesRegex(OllamaUnavailableError, 'a different model than granite4.1:8b'):
                    self.run_step(server, on_progress)
                self.assertEqual(server.requested, ['granite4.1:8b'])
                self.assertNotIn('executed', self.model)

    def test_an_answer_that_names_no_model_is_not_shown_as_confirmed(self):
        self.run_step(Server(self, reports=None))
        self.assertNotIn('executed', self.model)
        self.assertNotIn('confirmed', self.model)

    def test_the_model_list_names_the_server_of_every_loaded_model(self):
        shared, own = Server(self, loaded=['qwen2.5:7b']), Server(self, loaded=['granite4.1:8b'])
        with patch.object(rt, 'dedicated_enabled', return_value=True), \
                patch.object(rt, 'dedicated_urls', return_value=[own.url]):
            loaded = ModelSettings(self.root, url=shared.url).loaded()
        self.assertEqual([(item['name'], item['address'], item.get('server')) for item in loaded],
                         [('qwen2.5:7b', shared.address, None), ('granite4.1:8b', own.address, 'resumeops')])
        self.assertEqual(rt.address('http://user:secret@127.0.0.1:11440'), '127.0.0.1:11440')

    def test_a_build_without_ai_never_names_the_model_selected_meanwhile(self):
        inbox = self.root / 'inbox'
        inbox.mkdir()
        (inbox / 'approved.json').write_text(json.dumps({'profile': {}, 'target': {'approved': True}}), encoding='utf-8')
        (inbox / 'written.json').write_text('{}', encoding='utf-8')
        seen = {}

        def failing(candidate, output, *, ai, **kwargs):
            state = json.loads((inbox / '.resume-bot-state.json').read_text(encoding='utf-8')) \
                if (inbox / '.resume-bot-state.json').exists() else {}
            seen[candidate.name] = state.get(candidate.name, {}).get('ai_model')
            raise pipeline.BuildError('Fictional failure.')

        args = SimpleNamespace(inbox=inbox, output=self.root / 'output', no_polish=False, overleaf=False,
                               browser_profile=None, once=True, interval=30, max_pages=2)
        with patch.object(pipeline, 'process', failing):
            state = cli.watch(args, Ollama('qwen2.5:7b', 'http://127.0.0.1:9'))
        self.assertIsNone(state['approved.json'].get('ai_model'))
        self.assertEqual(state['written.json']['ai_model'], 'qwen2.5:7b')


class ShownModel(unittest.TestCase):
    # The real dashboard on a temporary workspace, as in test_dashboard_layout.
    setUpClass = classmethod(layout.DashboardLayoutTests.setUpClass.__func__)
    tearDownClass = classmethod(layout.DashboardLayoutTests.tearDownClass.__func__)

    def test_a_card_names_the_model_that_ran_and_the_panel_names_both_servers(self):
        from playwright.sync_api import expect

        playwright, browser = browser_or_skip(self)
        self.addCleanup(playwright.stop)
        self.addCleanup(browser.close)
        now = time.time()

        def step(**model):
            return [{'key': 'ranking', 'status': 'completed', 'started': now - 9, 'ended': now, 'ai_requests': 2,
                     'last_model': 'granite4.1:8b', 'models': {'granite4.1:8b': {'requests': 2, **model}}}]

        jobs = fake_jobs(4)
        jobs[0].update(ai_model='granite4.1:8b', execution=step(executed='granite4.1:8b', confirmed=2,
                                                                server='127.0.0.1:11440'))
        jobs[1].update(ai_model='granite4.1:8b', execution=None)
        jobs[2].update(ai_model='granite4.1:8b', execution=step())
        jobs[3].update(ai_model='granite4.1:8b', execution=step(executed='qwen2.5:7b', confirmed=2,
                                                                server='127.0.0.1:11434'))
        catalog = [{'name': name, 'label': name, 'installed': True, 'size': 5e9, 'server': server, 'address': address,
                    'loaded': {'vram_bytes': 1e9, 'bytes': 5e9}, 'availability': {'mode': mode, 'memory_ok': True}}
                   for name, server, address, mode in (('qwen2.5:7b', 'shared', '127.0.0.1:11434', 'shared'),
                                                       ('granite4.1:8b', 'resumeops', '127.0.0.1:11440', 'cpu'))]
        listed = {'selected': 'granite4.1:8b', 'default': 'qwen2.5:7b', 'selection_error': None,
                  'catalog': {'models': catalog, 'installed_inventory': True},
                  'loaded': [{'name': 'qwen2.5:7b', 'address': '127.0.0.1:11434'},
                             {'name': 'granite4.1:8b', 'address': '127.0.0.1:11440', 'server': 'resumeops'}]}
        for size in ({'width': 1280, 'height': 900}, {'width': 390, 'height': 850}):
            with self.subTest(size=size):
                page = browser.new_page(viewport=size)
                page.route('**/api/automation', lambda route: route.fulfill(json={'jobs': jobs}))
                page.route('**/api/ollama-model', lambda route: route.fulfill(json=listed))
                page.goto(self.origin)
                cards = page.locator('#auto-job-list > li')
                ran = cards.nth(0).get_by_text('Ran on granite4.1:8b', exact=True)
                expect(ran).to_have_attribute('title', 'Named by Ollama in 2 of 2 AI requests · 127.0.0.1:11440')
                expect(cards.nth(0).locator('.auto-execution-advanced')).to_contain_text('Ollama server 127.0.0.1:11440')
                expect(cards.nth(1).get_by_text('Selected model: granite4.1:8b', exact=True)).to_have_attribute(
                    'title', 'No AI request has run yet')
                expect(cards.nth(2).get_by_text('Selected model: granite4.1:8b', exact=True)).to_have_attribute(
                    'title', 'Ollama has not confirmed the model for this resume')
                expect(cards.nth(3).get_by_text('Ran on qwen2.5:7b (selected: granite4.1:8b)', exact=True)).to_be_attached()
                page.get_by_role('button', name='Model information').click()
                panel = page.get_by_role('region', name='Selected model details')
                expect(panel).to_contain_text('ResumeOps Ollama server (127.0.0.1:11440)')
                expect(panel).to_contain_text('qwen2.5:7b on 127.0.0.1:11434 (shared with other programs); '
                                              'granite4.1:8b on 127.0.0.1:11440')
                box = panel.bounding_box()
                self.assertGreaterEqual(box['x'], 0)
                self.assertLessEqual(box['x'] + box['width'], size['width'])
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), size['width'])
                page.close()
