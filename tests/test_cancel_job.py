"""Cancel job: one running resume stops at once; nothing is deleted and no other job is affected (21 Dec 2026).

ResumeOps could not stop a running resume: Delete refuses one that is being prepared, and would remove the reviewed
answers. A resume started by mistake on a large model held the only GPU slot for hours, and stopping it took a restart
of the dashboard and an edit of its database.

Every candidate, account and Ollama server here is a stand-in."""
import hashlib
import json
import os
import select
import sqlite3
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
import test_dashboard_layout as layout  # noqa: E402  (module imports, so their tests are not collected twice)
import test_intake as intake_tests  # noqa: E402
from automation_jobs import AutomationCapacity, AutomationJobs, CancelRefused  # noqa: E402
from resume_bot import gpu_gate  # noqa: E402
from resume_bot.automation import CONSENT_VERSION, AnswerError, NeedsInput  # noqa: E402
from resume_bot.cancellation import Cancellation, Cancelled, cancellable  # noqa: E402
from resume_bot.ollama import Ollama, OllamaUnavailableError  # noqa: E402
from resume_dashboard import Workspace, handler  # noqa: E402
from test_extraction_recovery import browser_or_skip  # noqa: E402

A, B = 'a' * 64, 'b' * 64
QUESTION = {'id': 'experience.0.company', 'section': 'experience', 'entry': 0, 'field': 'company', 'label': 'Employer',
            'explanation': 'Who did you work for?', 'value': ''}


def submission_for(text, role='Java Backend Developer'):
    return {'consent': CONSENT_VERSION, 'role': role, 'candidate': {
        'full_name': 'Asha Example (fictional)', 'phone': '+91 9000000001', 'email': 'asha@example.com', 'skills': 'Java',
        'background': f'{text} Built Java APIs at Example Labs (fictional).', 'work_experience': [], 'education': [],
        'projects': []}}


def until(condition, seconds=8):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = condition()
        if value:
            return value
        time.sleep(0.02)
    return condition()


class StandInOllama:
    """Answers by the first word of the prompt: SILENT never sends a byte, STREAM never stops, anything else is done
    at once. ``left``: the prompts whose caller disconnected before the end, as Ollama sees a cancelled request."""

    def __init__(self, test):
        self.asked, self.left, self.closing = [], [], threading.Event()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def gone(self):
                try:
                    return bool(select.select([self.connection], [], [], 0.02)[0]) and not self.connection.recv(1)
                except OSError:
                    return True

            def send(self, item):
                self.wfile.write(json.dumps(item).encode() + b'\n')

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.send({'models': []})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                self.close_connection = True
                word = body['prompt'].split()[0]
                fake.asked.append((word, body['stream']))
                if word == 'SILENT':
                    while not fake.closing.is_set():
                        if self.gone():
                            return fake.left.append(word)
                    return
                self.send_response(200)
                self.end_headers()
                try:
                    while word == 'STREAM' and not fake.closing.is_set():
                        self.send({'model': body['model'], 'response': 'x', 'done': False})
                        if self.gone():
                            return fake.left.append(word)
                    self.send({'model': body['model'], 'response': '{"ok": true}', 'done': True})
                except OSError:
                    fake.left.append(word)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.server_close)
        test.addCleanup(self.server.shutdown)
        test.addCleanup(self.closing.set)
        self.url = f'http://127.0.0.1:{self.server.server_port}'


class Jobs(unittest.TestCase):
    """A workspace whose AI is the stand-in, and the real worker thread when a test starts it."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        self.ollama = StandInOllama(self)
        # Its own GPU queue: never the one production uses on this computer.
        self.enterContext(patch.dict(os.environ, {'OLLAMA_URL': self.ollama.url, 'RESUMEOPS_GPU_SLOTS': '1',
                                                  'RESUMEOPS_GPU_GATE': str(self.root / 'gpu')}))
        self.enterContext(patch('resume_bot.ollama._gpu_devices', return_value=[]))
        (self.root / 'workspace').mkdir()
        self.workspace = Workspace(self.root / 'workspace', code_root=ROOT)
        self.workspace.automation_ready = lambda: True
        self.real_start = AutomationJobs.start
        self.enterContext(patch.object(AutomationJobs, 'start'))
        self.jobs = AutomationJobs(self.workspace)
        self.fell_back = []

    def work(self):
        """Run the real worker: each job makes one AI request, then waits for its review."""
        def read_facts(source, ai, progress, **_):
            word = next(word for word in ('SILENT', 'STREAM', 'ANSWER') if word in source)
            try:
                ai.generate(word + ' for a stand-in.', on_progress=progress)
            except Exception as error:  # as several AI steps do: carry on without the AI
                self.fell_back.append(error)
            raise NeedsInput({'full_name': 'Asha Example (fictional)'}, [dict(QUESTION)])
        self.enterContext(patch('resume_bot.automation.source_profile', side_effect=read_facts))
        self.real_start(self.jobs)
        self.addCleanup(self.stop)

    def stop(self):
        self.ollama.closing.set()
        self.jobs.stopping.set()
        self.jobs.wake.set()
        self.jobs.thread.join(10)

    def submit(self, text, owner=A, **kwargs):
        identifier = self.jobs.enqueue(owner, submission_for(text, **kwargs))
        self.jobs.wake.set()
        return identifier

    def row(self, identifier, owner=A):
        with closing(self.jobs.connection()) as db:
            row = db.execute('SELECT * FROM automation WHERE owner=? AND id=?', (owner, identifier)).fetchone()
        return dict(row) if row else None

    def status(self, identifier, owner=A):
        return self.row(identifier, owner)['status']

    def set(self, identifier, **values):
        with closing(self.jobs.connection()) as db, db:
            db.execute(f"UPDATE automation SET {','.join(name + '=?' for name in values)} WHERE id=?",
                       (*values.values(), identifier))


class RunningJobTests(Jobs):
    def test_a_job_waiting_for_its_first_token_stops_at_once_and_the_next_one_runs(self):
        self.work()
        running = self.submit('SILENT')
        self.assertTrue(until(lambda: self.ollama.asked), 'the model is working on it')
        waiting = self.submit('ANSWER', owner=B)
        before = self.row(running)
        started = time.monotonic()
        self.jobs.cancel(A, running)
        self.assertTrue(until(lambda: self.ollama.left), 'Ollama saw its caller leave, so it stops generating')
        self.assertTrue(until(lambda: self.status(waiting, B) == 'needs_input'), 'the next job ran to its review')
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(self.ollama.asked, [('SILENT', True), ('ANSWER', True)], 'never retried, nor sent again')
        self.assertEqual(self.fell_back, [], 'never continued without the AI')
        after = self.row(running)
        self.assertEqual((after['status'], after['stage'], after['error'], after['attempts']),
                         ('cancelled', 'Cancelled', None, 0))
        for column in set(before) - {'status', 'stage', 'updated', 'execution', 'percent'}:
            self.assertEqual(after[column], before[column], f'{column} is kept as it was')
        self.assertIn('SILENT', json.loads(after['checkpoints'])['source'], 'the saved steps too')

    def test_a_job_in_the_middle_of_an_answer_stops_at_once(self):
        self.work()
        running = self.submit('STREAM')
        self.assertTrue(until(lambda: 'Ollama' in self.row(running)['stage']), 'progress is arriving')
        self.jobs.cancel(A, running)
        self.assertTrue(until(lambda: self.ollama.left))
        self.assertTrue(until(lambda: not self.jobs.running), 'the worker let go of it')
        self.assertEqual((self.status(running), len(self.ollama.asked), self.fell_back), ('cancelled', 1, []))

    def test_a_job_waiting_for_the_gpu_leaves_the_queue(self):
        slot = None
        gpu_gate.folder().mkdir(parents=True)
        slot = gpu_gate._try(0)  # another ResumeOps process is generating
        try:
            self.work()
            running = self.submit('ANSWER')
            self.assertTrue(until(lambda: 'gpu_queue_started' in (self.row(running)['execution'] or '')))
            self.jobs.cancel(A, running)
            self.assertTrue(until(lambda: not self.jobs.running), 'it left without waiting for the other process')
        finally:
            slot.execute('ROLLBACK')
            slot.close()
        self.assertEqual((self.status(running), self.ollama.asked), ('cancelled', []))

    def test_a_waiting_job_never_starts_and_the_running_one_goes_on(self):
        self.work()
        running = self.submit('SILENT')
        self.assertTrue(until(lambda: self.ollama.asked))
        waiting = self.submit('ANSWER')
        self.jobs.cancel(A, waiting)
        self.assertEqual((self.status(running), self.ollama.left), ('processing', []), 'the running job is untouched')
        self.jobs.cancel(A, running)
        self.assertTrue(until(lambda: not self.jobs.running))
        time.sleep(0.2)
        self.assertEqual((self.status(waiting), self.ollama.asked), ('cancelled', [('SILENT', True)]))

    def test_the_step_that_was_running_is_shown_as_cancelled(self):
        self.work()
        running = self.submit('SILENT')
        self.assertTrue(until(lambda: self.ollama.asked))
        self.jobs.cancel(A, running)
        self.assertTrue(until(lambda: not self.jobs.running))
        [job] = self.jobs.list(A)
        step = job['execution'][-1]
        self.assertEqual((job['status'], job['cancellable'], step['key'], step['status']),
                         ('cancelled', False, 'facts', 'cancelled'))
        self.assertNotIn('ai_request', step, 'no AI request is shown as running')
        self.assertGreaterEqual(step['ended'], step['started'])
        self.assertNotIn('pending_stages', job, 'nothing is still to come')

    def test_a_cancellation_saved_by_another_process_stops_the_job_too(self):
        self.enterContext(patch('resume_bot.ollama.GPU_SAMPLE_INTERVAL', 0.1))
        self.work()
        running = self.submit('SILENT')
        self.assertTrue(until(lambda: self.ollama.asked))
        AutomationJobs(self.workspace).cancel(A, running)  # it does not hold this worker's cancel signal
        self.assertTrue(until(lambda: self.ollama.left))
        self.assertTrue(until(lambda: not self.jobs.running))
        self.assertEqual(self.status(running), 'cancelled')

    def test_a_job_cancelled_just_as_the_worker_chooses_it_is_not_started(self):
        chosen = self.submit('SILENT')
        test, raced = self, []

        class Racing(sqlite3.Connection):
            def execute(self, sql, *args):
                cursor = super().execute(sql, *args)
                if raced or 'next_retry<=?' not in sql:
                    return cursor
                row = cursor.fetchone()
                cursor.close()
                raced.append(row['id'])
                test.jobs.cancel(A, chosen)
                return unittest.mock.Mock(fetchone=lambda: row)

        def connection():
            db = sqlite3.connect(self.jobs.path, timeout=5, factory=Racing)
            db.row_factory = sqlite3.Row
            return db
        self.jobs.connection = connection
        self.work()
        self.assertTrue(until(lambda: raced))
        time.sleep(0.3)
        self.assertEqual((raced, self.status(chosen), self.ollama.asked), ([chosen], 'cancelled', []))


class WholePreparationTests(Jobs):
    """The real preparation of a candidate who needs no review, up to the resume builder."""
    LINES = ['Built payment APIs in Python and PostgreSQL.', 'Maintained REST services in Django.',
             'Wrote pytest suites for the payment API endpoints.', 'Added Celery tasks for nightly settlement files.',
             'Containerized the Django services with Docker for the staging setup.']

    def submit_whole(self, n):
        return self.jobs.enqueue(A, {'consent': CONSENT_VERSION, 'role': 'Python Backend Developer', 'candidate': {
            'full_name': f'Asha Example {n} (fictional)', 'phone': '+91 9000000002', 'email': 'asha@example.com',
            'skills': 'Python, Django, PostgreSQL, Git, FastAPI, Pydantic, Redis, Django REST Framework, Celery, Docker, pytest, '
                      'SQL, REST APIs, JWT',
            'work_experience': [{'company': 'Example Cloud (fictional)', 'position': 'Backend Engineer',
                                 'start': 'Jan 2022', 'end': 'Present', 'responsibilities': '\n'.join(self.LINES)}],
            'education': [{'degree': 'B.E. Computer Engineering', 'university': 'Example Institute (fictional)',
                           'graduation_year': '2019'}]}})

    def prepare(self, identifier, enqueue=None):
        """Prepare one job on this thread; returns the build requests sent to the resume builder."""
        sent = []

        def builder(data, approval=None):
            if enqueue:
                enqueue()
            sent.append(json.loads(data))
            return {'name': f'private-{A}-{"7" * 64}.json', 'created': True}
        with patch('resume_bot.generate.generate', lambda ai, prompt, **_: {'projects': []}), \
                patch('resume_bot.automation.generate', return_value={}), \
                patch.object(self.workspace, 'enqueue', side_effect=builder):
            row = next(row for row in self.rows() if row['id'] == identifier)
            self.jobs._prepare(row)
        return sent

    def rows(self):
        with closing(self.jobs.connection()) as db:
            return db.execute('SELECT * FROM automation').fetchall()

    def test_cancelled_before_any_step_nothing_is_built_and_no_step_undoes_it(self):
        real, writes = AutomationJobs._update, []

        def recorded(jobs, db, key, assignments, values):
            writes.append(assignments)
            return real(jobs, db, key, assignments, values)
        whole = self.submit_whole(0)
        with patch.object(AutomationJobs, '_update', recorded):
            self.assertEqual(len(self.prepare(whole)), 1)
        self.assertEqual(self.status(whole), 'handed_off', self.row(whole)['error'])
        steps = writes.index('updated=?')  # from there on the hand-off's own transaction (the next test)
        self.assertGreater(steps, 12, writes)
        self.set(whole, status='complete', payload=None)
        for step in range(steps):
            with self.subTest(step=step, write=writes[step]):
                identifier, count = self.submit_whole(step + 1), []

                def cancelling(jobs, db, key, assignments, values):
                    if len(count) == step:
                        self.jobs.cancel(A, identifier)
                    count.append(assignments)
                    return real(jobs, db, key, assignments, values)
                payload = self.row(identifier)['payload']
                with patch.object(AutomationJobs, '_update', cancelling):
                    self.assertEqual(self.prepare(identifier), [], 'nothing reaches the resume builder')
                row = self.row(identifier)
                self.assertEqual((row['status'], row['payload'], row['job']), ('cancelled', payload, None))
                self.assertLessEqual(len(count) - step, 2, 'the work stopped there')

    def test_a_job_cancelled_and_deleted_by_another_process_is_not_built(self):
        identifier, real, count = self.submit_whole(1), AutomationJobs._update, []

        def deleting(jobs, db, key, assignments, values):
            count.append(assignments)
            if len(count) == 5:
                other = AutomationJobs(self.workspace)
                other.cancel(A, identifier)
                other.delete(A, identifier)
            return real(jobs, db, key, assignments, values)
        with patch.object(AutomationJobs, '_update', deleting):
            self.assertEqual(self.prepare(identifier), [])
        self.assertIsNone(self.row(identifier), 'and it does not come back')

    def test_a_job_is_cancelled_or_built_never_both(self):
        identifier, outcome = self.submit_whole(1), []

        def cancel():
            try:
                self.jobs.cancel(A, identifier)
                outcome.append('cancelled')
            except CancelRefused as error:
                outcome.append(error.status)
        thread = threading.Thread(target=cancel)

        def while_the_request_is_published():
            thread.start()
            thread.join(0.5)
            self.assertEqual(outcome, [], 'the cancellation waits for the hand-off to be decided')
        self.assertEqual(len(self.prepare(identifier, while_the_request_is_published)), 1)
        thread.join(10)
        self.assertEqual((outcome, self.status(identifier)), ([409], 'handed_off'))

    def test_whatever_the_interrupted_step_reports_the_job_stays_cancelled(self):
        for n, error in enumerate((OllamaUnavailableError('Ollama is unreachable.'), OSError('connection reset'),
                                   sqlite3.OperationalError('locked'), ValueError('Content validation failed: x.'),
                                   NeedsInput({}, [dict(QUESTION)]), KeyError('unexpected'))):
            with self.subTest(error=type(error).__name__):
                identifier = self.submit(f'ANSWER {n}', owner=hashlib.sha256(str(n).encode()).hexdigest())
                owner = next(row['owner'] for row in self.rows() if row['id'] == identifier)
                before = self.row(identifier, owner)

                def fail(*args, **kwargs):
                    self.jobs.cancel(owner, identifier)
                    raise error
                with patch('resume_bot.automation.source_profile', side_effect=fail):
                    self.jobs._prepare(next(row for row in self.rows() if row['id'] == identifier))
                after = self.row(identifier, owner)
                self.assertEqual((after['status'], after['error'], after['attempts'], after['payload']),
                                 ('cancelled', None, 0, before['payload']))


class CancelRulesTests(Jobs):
    def test_every_job_the_builder_does_not_have_can_be_cancelled(self):
        for n, status in enumerate(('queued', 'processing', 'retrying', 'needs_input')):
            with self.subTest(status=status):
                identifier = self.submit(f'ANSWER {n}', owner=f'{n}' * 64)
                self.set(identifier, status=status, next_retry=5, error='A temporary problem.')
                self.assertTrue(self.jobs.list(f'{n}' * 64)[0]['cancellable'])
                self.jobs.cancel(f'{n}' * 64, identifier)
                row = self.row(identifier, f'{n}' * 64)
                self.assertEqual((row['status'], row['next_retry'], row['error']), ('cancelled', 0, None))

    def test_a_finished_or_handed_off_job_is_refused_and_unchanged(self):
        for n, status in enumerate(('handed_off', 'blocked')):
            with self.subTest(status=status):
                identifier = self.submit(f'ANSWER {n}')
                self.set(identifier, status=status, job=f'private-{A}-{"7" * 64}.json')
                before = self.row(identifier)
                self.assertFalse(next(job for job in self.jobs.list(A) if job['id'] == identifier)['cancellable'],
                                 'the builder stage also shows as processing')
                with self.assertRaises(CancelRefused) as caught:
                    self.jobs.cancel(A, identifier)
                self.assertEqual((caught.exception.status, self.row(identifier)), (409, before))

    def test_only_the_named_job_changes(self):
        mine, other, theirs = self.submit('ANSWER 1'), self.submit('ANSWER 2'), self.submit('ANSWER 1', owner=B)
        self.assertEqual(mine, theirs, 'the same request in another account')
        before = (self.row(other), self.row(theirs, B))
        self.jobs.cancel(A, mine)
        self.assertEqual((self.row(other), self.row(theirs, B)), before)
        for owner, identifier in ((A, 'f' * 64), (B, other)):
            with self.assertRaises(CancelRefused) as caught:
                self.jobs.cancel(owner, identifier)
            self.assertEqual(caught.exception.status, 404, "another account's job does not exist for this one")
        self.assertEqual((self.row(other), self.row(theirs, B)), before)

    def test_cancelling_twice_is_one_cancellation_with_one_record(self):
        identifier = self.submit('ANSWER')
        self.jobs.cancel(A, identifier, client={'via': 'loopback'})
        first = self.row(identifier)
        self.jobs.cancel(A, identifier, client={'via': 'loopback'})
        self.assertEqual(self.row(identifier), first)
        [record] = self.jobs.audit_log(A)
        self.assertEqual({key: record[key] for key in ('action', 'target', 'outcome', 'deleted', 'client')},
                         {'action': 'cancel', 'target': identifier, 'outcome': 'cancelled from queued', 'deleted': 0,
                          'client': {'via': 'loopback'}})

    def test_a_restart_never_starts_it_again(self):
        identifier = self.submit('ANSWER')
        self.set(identifier, status='needs_input', checkpoints=json.dumps(
            {'source': 'ANSWER', 'questions': [QUESTION], 'extraction': 'an older version'}))  # re-read on a restart
        self.jobs.cancel(A, identifier)
        kept = self.row(identifier)
        self.jobs = AutomationJobs(self.workspace)
        self.work()
        last = self.submit('ANSWER again')
        self.assertTrue(until(lambda: self.status(last) == 'needs_input'), 'the worker is running')
        self.assertEqual(self.row(identifier), kept)
        with self.assertRaises(AnswerError):
            self.jobs.answer(A, identifier, {QUESTION['id']: 'Example Labs (fictional)'})

    def test_the_same_request_again_is_a_new_job_and_the_cancelled_one_is_kept(self):
        first = self.submit('ANSWER')
        self.jobs.cancel(A, first)
        kept = self.row(first)
        second = self.submit('ANSWER')
        self.assertNotEqual(second, first)
        self.assertEqual(self.submit('ANSWER'), second, 'a repeated click is still the same job')
        self.assertEqual((self.status(second), self.row(first)), ('queued', kept))
        self.jobs.cancel(A, second)
        self.assertNotIn(self.submit('ANSWER'), (first, second))

    def test_a_cancelled_regeneration_can_be_started_again(self):
        source = self.submit('ANSWER')
        facts = {'full_name': 'Asha Example (fictional)', 'skills': ['Java'], 'experience': [], 'education': []}
        self.set(source, status='handed_off', facts=json.dumps(facts), origin=json.dumps({'bullets': []}))
        first = self.jobs.regenerate(A, source, 'Java Backend Developer')
        self.jobs.cancel(A, first)
        second = self.jobs.regenerate(A, source, 'Java Backend Developer')
        self.assertEqual((self.status(first), self.status(second)), ('cancelled', 'queued'))

    def test_cancelled_jobs_never_use_up_the_queue(self):
        for n in range(24):
            self.jobs.cancel(A, self.submit(f'ANSWER {n}'))
        self.assertEqual(self.status(self.submit('ANSWER last')), 'queued')
        for n in range(3):
            self.submit(f'ANSWER more {n}')
        with self.assertRaises(AutomationCapacity):
            self.submit('ANSWER one too many')

    def test_a_cancelled_application_can_be_processed_again(self):
        d = intake_tests.Desk(self)
        candidate = d.desk.submit(intake_tests.form(), intake_tests.key())['candidate']
        started = d.desk.start(candidate, intake_tests.OPERATOR)
        d.jobs.cancel(intake_tests.OPERATOR, started['job'])
        [entry] = d.desk.candidates(viewer=intake_tests.OPERATOR)
        self.assertEqual(entry['job']['status'], 'cancelled')
        again = d.desk.start(candidate, intake_tests.OPERATOR, again=True)
        self.assertTrue(again['created'])
        self.assertEqual([row['status'] for row in d.rows('SELECT status FROM automation ORDER BY created')],
                         ['cancelled', 'queued'])


class RequestTests(unittest.TestCase):
    """The AI client on its own."""

    def setUp(self):
        self.ollama = StandInOllama(self)
        root = self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True))
        self.enterContext(patch.dict(os.environ, {'RESUMEOPS_GPU_GATE': root, 'RESUMEOPS_GPU_SLOTS': '1'}))
        self.ai = Ollama('qwen2.5:7b', self.ollama.url)

    def test_cancelled_before_the_request_nothing_is_sent(self):
        job = Cancellation()
        job.cancel()
        with cancellable(job), self.assertRaises(Cancelled):
            self.ai.generate('ANSWER')
        self.assertEqual(self.ollama.asked, [])

    def test_a_request_without_streaming_stops_too(self):
        job = Cancellation()
        timer = threading.Timer(0.3, job.cancel)
        timer.start()
        self.addCleanup(timer.cancel)
        started = time.monotonic()
        with cancellable(job), self.assertRaises(Cancelled):
            self.ai.generate('SILENT')
        self.assertLess(time.monotonic() - started, 5)

    def test_a_request_outside_a_job_works_as_before(self):
        self.assertEqual(self.ai.generate('ANSWER', on_progress=lambda metrics: None), {'ok': True})
        with cancellable(Cancellation()):
            self.assertEqual(self.ai.generate('ANSWER'), {'ok': True})


class EndpointTests(Jobs):
    """The HTTP route: the confirmation, the same-origin token and the signed-in account only."""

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
            with urlopen(Request(self.origin + '/api/automation/cancel', data=json.dumps(body).encode(), headers=headers),
                         timeout=10) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read() or b'{}')

    def test_nothing_is_cancelled_without_the_confirmation_token_and_account(self):
        mine, theirs = self.submit('ANSWER', owner=self.me), self.submit('ANSWER theirs', owner=B)
        for body, headers, status in (
                ({'id': mine}, {}, 400), ({'id': mine, 'confirm': 'yes'}, {}, 400), ([mine], {}, 400),
                ({'id': 'not-an-id', 'confirm': 'CANCEL'}, {}, 400), ({'all': True, 'confirm': 'CANCEL'}, {}, 400),
                ({'id': mine, 'confirm': 'CANCEL', 'all': True}, {}, 400),
                ({'id': mine, 'confirm': 'CANCEL'}, {'X-Dashboard-Token': 'wrong'}, 403),
                ({'id': mine, 'confirm': 'CANCEL'}, {'Origin': 'https://attacker.example'}, 403),
                ({'id': theirs, 'confirm': 'CANCEL'}, {}, 404)):
            with self.subTest(body=body, headers=headers):
                self.assertEqual(self.post(body, **headers)[0], status)
        self.assertEqual((self.status(mine, self.me), self.status(theirs, B)), ('queued', 'queued'))

    def test_a_confirmed_cancellation_is_saved_and_recorded(self):
        mine = self.submit('ANSWER', owner=self.me)
        self.assertEqual(self.post({'id': mine, 'confirm': 'CANCEL'}), (200, {'id': mine, 'status': 'cancelled'}))
        self.assertEqual(self.status(mine, self.me), 'cancelled')
        [record] = self.jobs.audit_log(self.me)
        self.assertEqual((record['action'], record['target'], record['client']['via']), ('cancel', mine, 'loopback'))

    def test_a_job_with_the_builder_answers_why_it_is_refused(self):
        mine = self.submit('ANSWER', owner=self.me)
        self.set(mine, status='handed_off')
        status, answer = self.post({'id': mine, 'confirm': 'CANCEL'})
        self.assertEqual(status, 409)
        self.assertIn('can no longer be cancelled. Nothing was changed.', answer['error'])


class PageTests(unittest.TestCase):
    """The card, the confirmation and the Cancelled status, on the real page with a fictional list."""
    setUpClass, tearDownClass = classmethod(layout.DashboardLayoutTests.setUpClass.__func__), \
        classmethod(layout.DashboardLayoutTests.tearDownClass.__func__)
    setUp, show = layout.DashboardLayoutTests.setUp, layout.DashboardLayoutTests.open

    def open(self, width=1440, height=900, refuse=None):
        now = time.time()
        jobs = layout.fake_jobs(6)
        jobs[0].update(cancellable=True)  # waiting for its review
        jobs[1].update(stage='AI resume writing: every section with Ollama', percent=58, cancellable=True, execution=[
            {'key': 'submission', 'status': 'completed', 'started': now - 90, 'ended': now - 89, 'seconds': 1},
            {'key': 'experience', 'status': 'processing', 'started': now - 60, 'retries': 0, 'ai_requests': 1}])
        jobs[3].update(status='processing', stage='Compiling LaTeX with pdfLaTeX', percent=80, cancellable=False)
        self.sent = []

        def cancel(route):
            body = json.loads(route.request.post_data)
            self.sent.append(body)
            if refuse:
                return route.fulfill(status=409, content_type='application/json', body=json.dumps({'error': refuse}))
            job = next(job for job in jobs if job['id'] == body['id'])
            job.update(status='cancelled', stage='Cancelled', error=None, cancellable=False)
            if job.get('execution'):
                job['execution'][-1].update(status='cancelled', ended=time.time(), seconds=60)
            route.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'id': job['id'], 'status': 'cancelled'}))
        page = self.show(jobs, viewport={'width': width, 'height': height}, bypass_csp=True)
        page.route('**/api/automation/cancel', cancel)
        return page

    def card(self, page, n):
        return page.locator(f'#auto-job-list > li[data-id="{n:02d}{"f" * 62}"]')

    def test_only_jobs_that_can_be_cancelled_offer_it(self):
        page = self.open()
        offered = {n: self.card(page, n).get_by_role('button', name='Cancel job').count() for n in range(4)}
        self.assertEqual(offered, {0: 1, 1: 1, 2: 0, 3: 0}, 'not a stopped job, nor one the builder already has')

    def test_the_confirmation_names_the_job_and_keeping_it_changes_nothing(self):
        for width in (320, 390, 1440):
            with self.subTest(width=width):
                page = self.open(width=width, height=800)
                # A wide font on every platform: the Linux CI's is wider than Windows' Segoe UI.
                page.add_style_tag(content='* { font-family: Verdana, "DejaVu Sans", sans-serif !important; }')
                button = self.card(page, 1).get_by_role('button', name='Cancel job')
                dialog = page.get_by_role('dialog', name='Cancel this job?')
                for keep in (lambda: dialog.get_by_role('button', name='Keep job').click(),
                             lambda: page.keyboard.press('Escape'), lambda: page.keyboard.press('Enter')):
                    button.click()
                    dialog.wait_for()
                    text = dialog.inner_text()
                    self.assertIn('Candidate 01 Example', text)
                    self.assertIn('Nothing is deleted', text)
                    self.assertEqual(page.evaluate('document.activeElement.textContent'), 'Keep job', 'the safe choice')
                    for part in (dialog, dialog.get_by_role('button', name='Cancel job'), self.card(page, 1), button):
                        box = part.bounding_box()
                        self.assertGreaterEqual(box['x'], 0)
                        self.assertLessEqual(box['x'] + box['width'], width)
                    self.assertLessEqual(dialog.evaluate('node => node.scrollWidth - node.clientWidth'), 0)
                    keep()
                    dialog.wait_for(state='hidden')
                self.assertEqual(self.sent, [])
                self.assertEqual(self.card(page, 1).get_attribute('data-status'), 'processing')
                page.close()

    def test_a_confirmed_job_becomes_cancelled_and_the_others_stay_as_they_were(self):
        page = self.open()
        others = [self.card(page, n).inner_text() for n in (0, 2, 3)]
        self.assertEqual(page.locator('#auto-active').inner_text(), '3')
        self.card(page, 1).get_by_role('button', name='Cancel job').click()
        page.get_by_role('dialog').get_by_role('button', name='Cancel job').click()
        card = page.locator(f'#auto-job-list > li[data-id="01{"f" * 62}"][data-status=cancelled]')
        card.wait_for()
        self.assertEqual(self.sent, [{'id': '01' + 'f' * 62, 'confirm': 'CANCEL'}])
        self.assertEqual(card.locator('.auto-state strong').inner_text(), 'Cancelled')
        self.assertIn('Nothing was deleted', card.inner_text())
        self.assertEqual((card.get_by_role('button', name='Cancel job').count(), card.locator('progress').count()), (0, 0))
        self.assertEqual([self.card(page, n).inner_text() for n in (0, 2, 3)], others)
        self.assertEqual(page.locator('#auto-active').inner_text(), '2', 'no longer in progress')
        card.locator('.auto-execution > summary').click()
        self.assertEqual(card.locator('.auto-milestone[data-state=cancelled] .auto-milestone-chip').inner_text(), 'Cancelled')
        self.assertEqual(card.locator('.auto-milestone[data-state=processing], .auto-milestone[aria-current]').count(), 0)
        page.select_option('#auto-filter-status', 'cancelled')
        self.assertEqual(page.locator('#auto-job-list > li').count(), 1)

    def test_a_refusal_is_shown_in_the_confirmation(self):
        page = self.open(refuse='This resume is already with the resume builder.')
        self.card(page, 1).get_by_role('button', name='Cancel job').click()
        dialog = page.get_by_role('dialog')
        dialog.get_by_role('button', name='Cancel job').click()
        alert = dialog.get_by_role('alert')
        alert.filter(has_text='already with the resume builder').wait_for()
        self.assertEqual(self.card(page, 1).get_attribute('data-status'), 'processing')

    def test_the_candidates_page_shows_it_and_offers_process_again(self):
        page = self.browser.new_page(viewport={'width': 1440, 'height': 900})
        entry = {'candidate': 'RO-0001', 'created': 1, 'updated': 1, 'name': 'Asha Example', 'email': 'asha@example.com',
                 'phone': '+91 9000000001', 'role': 'Java Backend Developer', 'deleted': False, 'form': None, 'started': 1,
                 'versions': 1, 'ats': None, 'details_changed': False,
                 'job': {'id': 'c' * 64, 'status': 'cancelled', 'stage': 'Cancelled', 'percent': 48, 'error': None,
                         'revision': None, 'overleaf': None, 'next_retry': 0, 'updated': 1, 'candidates_own': False,
                         'elsewhere': False}}

        def answer(route):
            body = route.fetch().json()
            body['candidates'] = [entry]
            route.fulfill(status=200, content_type='application/json', body=json.dumps(body))
        page.route('**/api/intake/candidates*', answer)
        page.goto(self.origin + '/candidates')
        row = page.locator('#cd-rows > tr').first
        row.get_by_text('Asha Example').first.wait_for()
        self.assertEqual(row.locator('.cd-badge').inner_text(), 'Cancelled')
        self.assertEqual((row.get_by_role('button', name='Process again').count(), row.locator('progress').count()), (1, 0))
        page.select_option('#cd-status', 'cancelled')
        self.assertEqual(page.locator('#cd-rows .cd-badge').count(), 1)


if __name__ == '__main__':
    unittest.main()
