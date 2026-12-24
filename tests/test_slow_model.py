"""A model far too slow for this computer stops its job within minutes, and the same job continues on the default
model (23 Dec 2026).

mistral-small3.2:24b, chosen for one resume, ran for 11 hours at 0.03 tokens a second and was shown as running at 60%
the whole time: with TeleAutomation's model on the GPU only 1.1 GB of its 15 GB fitted there, and the rest was read from
disk for every token. Each request was allowed up to 12 hours, because its time limit grew with the measured speed; a
request that did reach a limit was tried again on the same model, up to 8 times. The card said 49% of the model was in
VRAM. Every candidate, account and Ollama server here is a stand-in.

The first floor, 1 token a second, also stopped gemma4:26b-a4b-it-qat at 0.93 (24 Dec 2026), about an hour for a
resume: the floor is 0.5, and a stopped job says how long its model would have taken."""
import hashlib
import json
import os
import select
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
sys.path.insert(0, str(ROOT / 'tests'))
import test_cancel_job as cancel_tests  # noqa: E402  (module imports, so their tests are not collected twice)
import test_dashboard_layout as layout  # noqa: E402
from automation_jobs import RESUME_OUTPUT_TOKENS, TOO_SLOW_STAGE, CancelRefused, writing_time  # noqa: E402
from resume_bot import ollama as ollama_module  # noqa: E402
from resume_bot.automation import NeedsInput  # noqa: E402
from resume_bot.cancellation import Cancellation, cancellable  # noqa: E402
from resume_bot.ollama import ModelTooSlow, Ollama, OllamaTooSlowError, OllamaUnavailableError  # noqa: E402
from resume_dashboard import handler  # noqa: E402

A, B = cancel_tests.A, cancel_tests.B
until = cancel_tests.until
SLOW_MODEL = 'mistral-small3.2:24b'


class Server:
    """Streams by the first word of the prompt: SLOW one token every 50 ms until its caller leaves, FAST 300 tokens at
    once, MUTE nothing at all. /api/ps reports ``loaded``."""

    def __init__(self, test):
        self.left, self.loaded, self.closing = [], [], threading.Event()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def gone(self, wait=0.0):
                try:
                    return bool(select.select([self.connection], [], [], wait)[0]) and not self.connection.recv(1)
                except OSError:
                    return True

            def send(self, item):
                self.wfile.write(json.dumps(item).encode() + b'\n')
                self.wfile.flush()

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.send({'models': fake.loaded})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                self.close_connection = True
                word = body['prompt'].split()[0]
                if word == 'MUTE':
                    while not fake.closing.is_set():
                        if self.gone(0.02):
                            return fake.left.append(word)
                    return
                self.send_response(200)
                self.end_headers()
                try:
                    if word == 'SLOW':
                        while not fake.closing.is_set():
                            self.send({'model': body['model'], 'response': 'x', 'done': False})
                            if self.gone(0.05):
                                return fake.left.append(word)
                        return
                    self.send({'model': body['model'], 'response': '{"ok": "', 'done': False})
                    for _ in range(300):
                        self.send({'model': body['model'], 'response': 'x', 'done': False})
                        time.sleep(0.004)
                    self.send({'model': body['model'], 'response': '"}', 'done': True, 'eval_count': 302})
                except OSError:
                    fake.left.append(word)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.server_close)
        test.addCleanup(self.server.shutdown)
        test.addCleanup(self.closing.set)
        self.url = f'http://127.0.0.1:{self.server.server_port}'


class RequestTests(unittest.TestCase):
    """One request: stopped once its answer shows the model is far too slow, never before."""

    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        self.enterContext(patch.dict(os.environ, {'RESUMEOPS_GPU_SLOTS': '1', 'RESUMEOPS_GPU_GATE': str(folder / 'gpu')}))
        self.enterContext(patch('resume_bot.ollama._gpu_devices', return_value=[]))
        # 120 s of a 0.5 token/s floor, at test speed: 0.5 s of a 50 token/s floor (SLOW sends 20 a second).
        self.enterContext(patch.object(ollama_module, 'SPEED_GRACE', 0.5))
        self.enterContext(patch.object(ollama_module, 'MIN_TOKENS_PER_SECOND', 50.0))
        self.ollama = Server(self)

    def test_an_answer_far_too_slow_is_stopped_and_ollama_sees_its_caller_leave(self):
        started = time.monotonic()
        with self.assertRaises(OllamaTooSlowError) as caught:
            Ollama(SLOW_MODEL, self.ollama.url).generate('SLOW answer, please.', on_progress=lambda _: None)
        self.assertLess(time.monotonic() - started, 5)
        self.assertRegex(str(caught.exception), rf'^{SLOW_MODEL} answered at \d+\.\d\d tokens a second on this computer')
        self.assertTrue(str(caught.exception).endswith(', below the 50 tokens a second ResumeOps needs. It was stopped: '
                                                       'choose a smaller model.'))
        self.assertTrue(0 < caught.exception.rate < 50, 'the speed it answered at')
        self.assertTrue(until(lambda: self.ollama.left == ['SLOW']), 'Ollama stops generating')

    def test_a_model_fast_enough_is_never_stopped(self):
        answer = Ollama('qwen2.5:7b', self.ollama.url).generate('FAST answer, please.', on_progress=lambda _: None)
        self.assertEqual(answer, {'ok': 'x' * 300})
        self.assertEqual(self.ollama.left, [])

    def test_inside_a_job_no_step_can_carry_on_without_the_ai(self):
        with self.assertRaises(ModelTooSlow) as caught, cancellable(Cancellation()):
            try:
                Ollama(SLOW_MODEL, self.ollama.url).generate('SLOW answer, please.', on_progress=lambda _: None)
            except Exception:  # as several AI steps do
                self.fail('the step would have carried on with fallback text')
        self.assertIn('on this computer', str(caught.exception))

    def test_a_resumeops_server_silent_for_its_whole_timeout_is_too_slow_not_unavailable(self):
        settings = {'url': self.ollama.url, 'deadline': 30, 'timeout': 0.3, 'options': {}, 'think': None,
                    'keep_alive': None}
        with self.assertRaisesRegex(OllamaTooSlowError, 'did not answer within') as caught:
            Ollama(SLOW_MODEL, self.ollama.url)._send('MUTE answer.', on_progress=lambda _: None, settings=settings)
        self.assertIsNone(caught.exception.rate, 'no speed to tell')
        self.assertNotIn('tokens a second', str(caught.exception))
        # The shared service keeps its own meaning: a timeout there is an Ollama problem, retried as before.
        with self.assertRaises(OllamaUnavailableError) as caught:
            Ollama('qwen2.5:7b', self.ollama.url, timeout=0.3).generate('MUTE answer.', on_progress=lambda _: None)
        self.assertNotIsInstance(caught.exception, OllamaTooSlowError)

    def test_the_share_in_vram_is_of_the_whole_model_file(self):
        self.ollama.loaded = [{'name': SLOW_MODEL, 'model': SLOW_MODEL, 'size': 2_300_000_000,
                               'size_vram': 1_100_000_000}]
        whole = type('Profile', (), {'url': self.ollama.url, 'last': None, 'weights': lambda self: 15_000_000_000})()
        self.assertEqual(Ollama(SLOW_MODEL, profile=whole)._placement(timeout=2)['gpu_percent'], 7)
        self.assertEqual(Ollama(SLOW_MODEL, self.ollama.url)._placement(timeout=2)['gpu_percent'], 48,
                         'without the file size, as Ollama reports it')


class FloorTests(unittest.TestCase):
    """Where the floor sits, and what a stopped job says about the time its model would have taken."""

    @unittest.skipIf('RESUMEOPS_MIN_TOKENS_PER_SECOND' in os.environ, 'this run sets its own floor')
    def test_a_model_that_finishes_a_resume_in_about_an_hour_runs_on(self):
        floor = ollama_module.MIN_TOKENS_PER_SECOND
        self.assertLess(floor, 0.93, 'gemma4:26b-a4b-it-qat answered at 0.93 tokens a second (24 Dec 2026)')
        measured = {'gemma4:31b-it-qat': 0.026, 'mistral-small3.2:24b': 0.031, 'phi4:14b': 0.053, 'qwen3:14b': 0.057}
        for model, rate in measured.items():  # 6 to 20 hours for one resume (December 2026)
            self.assertLess(rate * 5, floor, f'{model} is stopped well before it could pass')

    def test_the_time_a_stopped_model_would_have_taken(self):
        self.assertEqual(RESUME_OUTPUT_TOKENS, 2000)
        self.assertEqual(writing_time(0.031), " At that speed a resume's AI writing would take about 18 hours.")
        self.assertEqual(writing_time(0.45), " At that speed a resume's AI writing would take about 74 minutes.")
        self.assertEqual(writing_time(40), " At that speed a resume's AI writing would take about 1 minute.")
        self.assertEqual(writing_time(None), '', 'a model that sent nothing has no speed to tell')


class SlowJobs(cancel_tests.Jobs):
    def work_with(self, words):
        """The real worker; each preparation makes one AI request with the next word, then waits for its review."""
        words = iter(words)

        def read_facts(source, ai, progress, **_):
            try:
                ai.generate(next(words) + ' for a stand-in.', on_progress=progress)
            except Exception as error:  # as several AI steps do: carry on without the AI
                self.fell_back.append(error)
            raise NeedsInput({'full_name': 'Asha Example (fictional)'}, [dict(cancel_tests.QUESTION)])
        self.enterContext(patch('resume_bot.automation.source_profile', side_effect=read_facts))
        self.real_start(self.jobs)
        self.addCleanup(self.stop)

    def audits(self):
        with closing(self.jobs.connection()) as db:
            return [dict(row) for row in db.execute("SELECT * FROM audit WHERE action='continue'")]


class TooSlowJobTests(SlowJobs):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(ollama_module, 'SPEED_GRACE', 0.3))
        self.slow = patch.object(ollama_module, 'MIN_TOKENS_PER_SECOND', 1e9)  # every stream is far too slow
        self.slow.start()
        self.addCleanup(patch.stopall)

    def test_the_job_stops_once_keeps_everything_and_the_next_one_runs(self):
        self.work_with(['STREAM', 'ANSWER'])
        slow = self.submit('STREAM')
        self.assertTrue(until(lambda: self.status(slow) == 'blocked'), 'stopped within moments, not hours')
        self.slow.stop()
        after = self.row(slow)
        self.assertEqual((after['stage'], after['attempts'], after['next_retry']), (TOO_SLOW_STAGE, 0, 0),
                         'never retried on the same model')
        self.assertIn('tokens a second on this computer', after['error'])
        self.assertIn("ResumeOps needs. It was stopped: choose a smaller model. At that speed a resume's AI writing would "
                      'take about ', after['error'])
        self.assertTrue(after['error'].endswith(f'Nothing this job had done was lost: it can continue on '
                                                f'{self.jobs.default_model()}.'))
        self.assertEqual(self.ollama.asked, [('STREAM', True)], 'never sent again, nor without streaming')
        self.assertEqual(self.fell_back, [], 'no step carried on without the AI')
        self.assertTrue(until(lambda: self.ollama.left == ['STREAM']), 'Ollama stopped generating')
        self.assertIn('STREAM', json.loads(after['checkpoints'])['source'], 'the steps already done are kept')
        self.assertIn('Asha Example (fictional)', after['payload'], 'and the submission')
        [step] = [step for step in json.loads(after['execution']) if step['status'] == 'failed']
        self.assertIn('tokens a second', step['reason'])
        waiting = self.submit('ANSWER', owner=B)
        self.assertTrue(until(lambda: self.status(waiting, B) == 'needs_input'), 'the next job ran')

    def test_the_same_job_continues_on_the_default_model_from_where_it_stopped(self):
        default = self.jobs.default_model()
        self.work_with(['STREAM', 'ANSWER'])
        slow = self.submit('STREAM')
        self.assertTrue(until(lambda: self.status(slow) == 'blocked'))
        self.slow.stop()
        self.set(slow, ai_model=SLOW_MODEL)  # it ran on the dedicated server, which is not started in tests
        [job] = self.jobs.list(A)
        self.assertEqual(job.get('continue_model'), default)
        before = self.row(slow)
        self.assertEqual(self.jobs.continue_on_default(A, slow), default)
        self.assertTrue(until(lambda: self.status(slow) == 'needs_input'), 'it continued')
        after = self.row(slow)
        self.assertEqual((after['ai_model'], after['attempts']), (default, 0))
        self.assertEqual(after['payload'], before['payload'])
        self.assertEqual(json.loads(after['checkpoints'])['source'], json.loads(before['checkpoints'])['source'])
        self.assertEqual(self.ollama.asked, [('STREAM', True), ('ANSWER', True)])
        self.assertEqual(len(self.jobs.list(A)), 1, 'the same job: no new one was made')
        [record] = self.audits()
        self.assertEqual((record['owner'], record['target']), (A, slow))
        self.assertIn(f'continue on {default} after {SLOW_MODEL}', record['outcome'])


class ContinueRulesTests(SlowJobs):
    def test_only_a_stopped_job_that_keeps_its_preparation_continues(self):
        default = self.jobs.default_model()
        cases = {'blocked': ('blocked', True, SLOW_MODEL), 'retrying': ('retrying', True, 'phi4:14b'),
                 'queued': ('queued', True, SLOW_MODEL), 'processing': ('processing', True, SLOW_MODEL),
                 'needs_input': ('needs_input', True, SLOW_MODEL), 'handed_off': ('handed_off', True, SLOW_MODEL),
                 'cancelled': ('cancelled', True, SLOW_MODEL), 'nothing kept': ('blocked', False, SLOW_MODEL),
                 'already default': ('blocked', True, default), 'model unknown': ('blocked', True, None)}
        ids = {}
        for n, (name, (status, kept, model)) in enumerate(cases.items()):
            ids[name] = self.submit(f'ANSWER {n}')
            self.set(ids[name], status=status, ai_model=model, **({} if kept else {'payload': None}))
        listed = {job['id']: job.get('continue_model') for job in self.jobs.list(A)}
        self.assertEqual({name for name in cases if listed[ids[name]]}, {'blocked', 'retrying'})
        before = {name: self.row(identifier) for name, identifier in ids.items()}
        for name in cases:
            if name in ('blocked', 'retrying'):
                continue
            with self.assertRaises(CancelRefused) as caught:
                self.jobs.continue_on_default(A, ids[name])
            self.assertEqual(caught.exception.status, 409, name)
            self.assertEqual(self.row(ids[name]), before[name], f'{name}: nothing changed')
        with self.assertRaises(CancelRefused) as caught:
            self.jobs.continue_on_default(B, ids['blocked'])  # another account's job
        self.assertEqual(caught.exception.status, 404)
        for name in ('blocked', 'retrying'):
            self.jobs.continue_on_default(A, ids[name])
            after = self.row(ids[name])
            self.assertEqual((after['status'], after['ai_model'], after['stage'], after['error'], after['next_retry']),
                             ('queued', default, f'Waiting to continue on {default}', None, 0))
            for column in set(after) - {'status', 'ai_model', 'stage', 'error', 'attempts', 'next_retry', 'updated'}:
                self.assertEqual(after[column], before[name][column], f'{name}: {column} is kept')
        for name in set(cases) - {'blocked', 'retrying'}:
            self.assertEqual(self.row(ids[name]), before[name], f'{name} is untouched')
        self.assertEqual(len(self.audits()), 2)


class EndpointTests(SlowJobs):
    """POST /api/automation/continue: the same-origin token and the signed-in account's own job only."""

    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.workspace, '', 'token'))
        self.origin = f'http://127.0.0.1:{self.server.server_port}'
        self.server.RequestHandlerClass = handler(self.workspace, self.origin, 'token')
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(lambda: self.server.RequestHandlerClass.stop_imports())
        self.addCleanup(self.server.shutdown)
        self.me = hashlib.sha256((self.origin + '\0loopback').encode()).hexdigest()

    def post(self, body, **headers):
        headers = {'Origin': self.origin, 'X-Dashboard-Token': 'token', 'Content-Type': 'application/json', **headers}
        try:
            with urlopen(Request(self.origin + '/api/automation/continue', data=json.dumps(body).encode(),
                                 headers=headers), timeout=10) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read() or b'{}')

    def stopped(self, **values):
        identifier = self.submit('ANSWER', owner=self.me)
        self.set(identifier, **{'status': 'blocked', 'stage': TOO_SLOW_STAGE, 'ai_model': SLOW_MODEL, **values})
        return identifier

    def test_the_account_continues_its_own_stopped_job(self):
        identifier = self.stopped()
        default = self.jobs.default_model()
        self.assertEqual(self.post({'id': identifier}), (200, {'id': identifier, 'status': 'queued', 'model': default}))
        self.assertEqual((self.status(identifier, self.me), self.row(identifier, self.me)['ai_model']),
                         ('queued', default))

    def test_nothing_changes_without_the_token_or_with_another_request(self):
        identifier = self.stopped()
        before = self.row(identifier, self.me)
        self.assertEqual(self.post({'id': identifier}, **{'X-Dashboard-Token': 'wrong'})[0], 403)
        self.assertEqual(self.post({'id': 'x'})[0], 400)
        self.assertEqual(self.post({'id': identifier, 'model': 'phi4:14b'})[0], 400, 'only the default model')
        self.assertEqual(self.row(identifier, self.me), before)

    def test_a_job_that_cannot_continue_says_why(self):
        identifier = self.stopped(status='handed_off')
        status, body = self.post({'id': identifier})
        self.assertEqual(status, 409)
        self.assertIn('Nothing was changed', body['error'])
        self.assertEqual(self.post({'id': 'c' * 64})[0], 404)


class PageTests(unittest.TestCase):
    """The stopped card on the real page with a fictional list: why it stopped, and Continue on the default model."""
    setUpClass, tearDownClass = classmethod(layout.DashboardLayoutTests.setUpClass.__func__), \
        classmethod(layout.DashboardLayoutTests.tearDownClass.__func__)
    setUp, show = layout.DashboardLayoutTests.setUp, layout.DashboardLayoutTests.open
    ERROR = (f'{SLOW_MODEL} answered at 0.03 tokens a second on this computer (only 2 of its 40 layers fit on the GPU; '
             "the rest is read from disk), below the 0.5 tokens a second ResumeOps needs. It was stopped: choose a "
             "smaller model. At that speed a resume's AI writing would take about 18 hours. Nothing this job had done "
             'was lost: it can continue on qwen2.5:7b.')

    def open(self, width=1440, height=900):
        jobs = layout.fake_jobs(6)
        jobs[2].update(stage=TOO_SLOW_STAGE, error=self.ERROR, ai_model=SLOW_MODEL, continue_model='qwen2.5:7b')
        self.sent = []

        def resume(route):
            body = json.loads(route.request.post_data)
            self.sent.append(body)
            job = next(job for job in jobs if job['id'] == body['id'])
            job.update(status='queued', stage='Waiting to continue on qwen2.5:7b', error=None, percent=20,
                       ai_model='qwen2.5:7b', continue_model=None)
            route.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'id': job['id'], 'status': 'queued', 'model': 'qwen2.5:7b'}))
        page = self.show(jobs, viewport={'width': width, 'height': height}, bypass_csp=True)
        page.route('**/api/automation/continue', resume)
        return page

    def card(self, page, n):
        return page.locator(f'#auto-job-list > li[data-id="{n:02d}{"f" * 62}"]')

    def test_the_stopped_card_says_why_and_continues_the_same_job(self):
        for width in (390, 1440):
            with self.subTest(width=width):
                page = self.open(width=width)
                offered = {n: self.card(page, n).get_by_role('button', name='Continue on qwen2.5:7b').count()
                           for n in range(4)}
                self.assertEqual(offered, {0: 0, 1: 0, 2: 1, 3: 0})
                card = self.card(page, 2)
                self.assertIn('0.03 tokens a second on this computer', card.inner_text())
                button = card.get_by_role('button', name='Continue on qwen2.5:7b')
                box = button.bounding_box()
                self.assertGreaterEqual(box['x'], 0)
                self.assertLessEqual(box['x'] + box['width'], width)
                button.click()
                page.wait_for_function("document.getElementById('auto-delete-status').textContent.includes('continues')")
                self.assertEqual(self.sent[-1], {'id': '02' + 'f' * 62})
                self.assertIn('continues on qwen2.5:7b from where it stopped. Nothing was deleted.',
                              page.locator('#auto-delete-status').inner_text())
                page.wait_for_function(
                    "!document.querySelector('#auto-job-list > li[data-id^=\"02\"] .auto-continue')")
                page.close()


if __name__ == '__main__':
    unittest.main()
