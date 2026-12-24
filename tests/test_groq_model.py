"""GPT-OSS 120B on Groq's free plan (resume_bot.groq), against a Groq stand-in on this computer.

The real API is never reached and no real key is read: every test points RESUMEOPS_GROQ_URL at a loopback server and
sets its own fictional key. The candidate is the fictional Java applicant of tests/fixtures/it_roles."""
import json
import os
import re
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

from resume_bot import groq, privacy
from resume_bot.cancellation import Cancellation, Cancelled, cancellable
from resume_bot.execution import Execution, observe, stage
from resume_bot.model_settings import ModelSettings
from resume_bot.privacy import Identity, PrivacyError

ROOT = Path(__file__).resolve().parents[1]
FORM = json.loads((ROOT / 'tests' / 'fixtures' / 'it_roles' / 'java_backend_experienced.json').read_text('utf-8'))
PERSONAL = (FORM['full_name'], 'Arjun', 'Testcase', FORM['email'], FORM['phone'], FORM['location'],
            'leetcode.com/arjun-testcase')
PROMPT = (f'Write the summary of this candidate as JSON.\nFull name: {FORM["full_name"]}\nEmail: {FORM["email"]}\n'
          f'Phone: {FORM["phone"]}\nLocation: {FORM["location"]}\nProfile: {FORM["coding_platforms"][0]["url"]}\n'
          'Arjun built REST APIs with Java 17 and Spring Boot in 2022-2023, cutting response time from 900 ms to '
          '300 ms on servers with 16 GB RAM.\n' + json.dumps({'full_name': FORM['full_name'], 'email': FORM['email']}))
FREE_HEADERS = {'x-ratelimit-limit-requests': '100', 'x-ratelimit-limit-tokens': '8000',
                'x-ratelimit-remaining-tokens': '7400', 'x-ratelimit-reset-tokens': '4.5s',
                'x-ratelimit-reset-requests': '2h52m48s'}


class FakeGroq:
    """Groq's chat completions, as the free plan answers them; ``script`` answers the next requests."""

    def __init__(self, test):
        self.received, self.script, self.remaining = [], [], 90
        self.limit_requests = 100
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                fake.received.append({'path': self.path, 'auth': self.headers.get('Authorization'), 'body': body})
                status, headers, payload = fake.answer(body)
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.server_close)
        test.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}'

    def headers(self):
        self.remaining -= 1
        return {**FREE_HEADERS, 'x-ratelimit-limit-requests': str(self.limit_requests),
                'x-ratelimit-remaining-requests': str(self.remaining)}

    @staticmethod
    def completion(content, finish='stop'):
        return {'model': groq.GROQ_MODEL, 'choices': [{'message': {'role': 'assistant', 'content': content},
                                                        'finish_reason': finish}],
                'usage': {'prompt_tokens': 310, 'completion_tokens': 120, 'total_tokens': 430,
                          'prompt_time': 0.05, 'completion_time': 0.25}}

    def answer(self, body):
        if body['messages'][-1]['content'] == 'Reply with OK.':
            return 200, self.headers(), self.completion('OK')
        if self.script:
            step = self.script.pop(0)
            if callable(step):
                return step(body)
            return step
        # The usual answer: the summary names the candidate by placeholder, as the instructions ask.
        return 200, self.headers(), self.completion(json.dumps({'summary': '[NAME_1] builds Java services.',
                                                                'contact': '[EMAIL_1]'}))

    def candidate_requests(self):
        return [item for item in self.received if item['body']['messages'][-1]['content'] != 'Reply with OK.']


class Local:
    """The default model (qwen2.5:7b) stand-in that Groq's requests fall back to."""

    def __init__(self):
        self.model, self.prompts, self.limits = 'qwen2.5:7b', [], []

    def factory(self, *limits):
        self.limits.append(limits)
        return self

    def generate(self, prompt, schema=None, on_progress=None):
        self.prompts.append(prompt)
        return {'summary': 'Written on this laptop.'}


class GroqCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.fake = FakeGroq(self)
        self.enterContext(patch.dict(os.environ, {'RESUMEOPS_GROQ_URL': self.fake.url,
                                                 'GROQ_API_KEY': 'gsk_fictional0123456789'}))
        os.environ.pop('RESUMEOPS_GROQ_LEDGER', None)
        self.local = Local()
        self.client = groq.GroqModel(self.root, self.local.factory)
        self.ledger = groq.Ledger(self.root)

    def job(self, *prompts, client=None, job='job-1', learn=True):
        """Run ``prompts`` as one job's drafting step; returns (answers, the step's execution row)."""
        execution = Execution()
        answers = []
        with privacy.scope(job) as identity, observe(execution):
            if learn:
                identity.learn(FORM)
            stage('summary')
            for prompt in prompts:
                answers.append((client or self.client).generate(prompt, schema={'type': 'object'}))
        return answers, execution.events[-1]

    def outcomes(self):
        with closing(sqlite3.connect(self.ledger.path)) as db:
            return [row[0] for row in db.execute('SELECT outcome FROM requests ORDER BY rowid')]


class PrivacyTests(unittest.TestCase):
    def test_contact_details_links_and_ids_are_withheld_and_restored(self):
        identity = Identity('job')
        identity.learn(FORM)
        text = PROMPT + '\nDate of birth: 12/05/1998\nPAN: ABCDE1234F\nlinkedin.com/in/arjun-t\nCall 9000010003.'
        redacted, mapping = identity.redact(text)
        for value in (*PERSONAL, '12/05/1998', 'ABCDE1234F', 'linkedin.com/in/arjun-t', '9000010003'):
            self.assertNotIn(value, redacted)
        # What the resume is written from stays: technologies, numbers, years, and "RAM" beside a name part.
        for kept in ('Java 17', 'Spring Boot', '2022-2023', '900 ms', '16 GB RAM', 'Date of birth: ['):
            self.assertIn(kept, redacted)
        self.assertIn('{"full_name": "[NAME_1]", "email": "[EMAIL_1]"}', redacted)
        self.assertEqual(Identity.restore({'all': redacted, 'list': ['[NAME_2] led']}, mapping),
                         {'all': text, 'list': ['Arjun led']})

    def test_a_placeholder_that_stands_for_nothing_is_refused(self):
        identity = Identity()
        identity.learn(FORM)
        _, mapping = identity.redact(PROMPT)
        with self.assertRaisesRegex(PrivacyError, r'\[NAME_9\]'):
            Identity.restore({'summary': '[NAME_9] led the team.'}, mapping)
        for rewritten in ('NAME_1 led the team.', 'Write to [Email 1].', 'Call {PHONE_1}.'):
            with self.subTest(rewritten=rewritten), self.assertRaisesRegex(PrivacyError, 'changed a placeholder'):
                Identity.restore({'summary': rewritten}, mapping)

    def test_the_identity_belongs_to_one_job(self):
        self.assertIsNone(privacy.current())
        with privacy.scope('a'):
            privacy.learn(FORM)
            self.assertTrue(privacy.scope_identity().known)
            with privacy.scope('b'):
                self.assertIsNone(privacy.scope_identity())  # the next job starts knowing no one
        self.assertIsNone(privacy.current())
        privacy.learn(FORM)  # outside a job: nothing to keep
        self.assertIsNone(privacy.current())


class RequestTests(GroqCase):
    def test_a_known_candidate_is_sent_without_personal_details_and_the_answer_restored(self):
        (answer,), row = self.job(PROMPT)
        self.assertEqual(answer, {'summary': 'Arjun Testcase builds Java services.',
                                  'contact': 'arjun.testcase@example.com'})
        sent = self.fake.candidate_requests()
        self.assertEqual(len(sent), 1)
        body = json.dumps(sent[0]['body'])
        for value in PERSONAL:
            self.assertNotIn(value, body)
        self.assertEqual(sent[0]['auth'], 'Bearer gsk_fictional0123456789')
        request = sent[0]['body']
        self.assertEqual((request['model'], request['reasoning_effort'], request['include_reasoning'],
                          request['response_format']['type']), ('openai/gpt-oss-120b', 'low', False, 'json_schema'))
        self.assertLessEqual(len(request['messages'][1]['content']) / groq.CHARS_PER_TOKEN
                             + request['max_completion_tokens'], groq.FREE['tokens_per_minute'])
        model = row['models'][groq.MODEL]
        self.assertEqual((model['executed'], model['confirmed'], model['server'], model['prompt_tokens']),
                         (groq.MODEL, 1, 'api.groq.com', 310))
        self.assertNotIn('model_fallback', row)
        self.assertEqual(self.local.prompts, [])
        # The plan was checked once, with no candidate data, before the first candidate request.
        self.assertEqual(self.fake.received[0]['body']['messages'], [{'role': 'user', 'content': 'Reply with OK.'}])
        self.assertEqual(self.outcomes(), ['probe', 'ok'])
        self.job(PROMPT, job='job-2')
        self.assertEqual(self.outcomes(), ['probe', 'ok', 'ok'])

    def test_usage_is_counted_per_day_with_the_quota_groq_reported(self):
        self.job(PROMPT, PROMPT)
        usage = self.ledger.summary()
        today = usage['history'][0]
        self.assertEqual((today['day'], today['requests'], today['tokens'], today['resumes'],
                          today['fallback_requests']), (time.strftime('%Y-%m-%d'), 3, 1290, 1, 0))
        self.assertEqual(usage['left']['requests'], 87)  # what Groq reported after the last request
        self.assertEqual(usage['left']['tokens'], 200000 - 1290)
        self.assertEqual((usage['reported']['remaining_tokens'], usage['reported']['reset_requests']), (7400, 10368))
        status = groq.status(self.root)
        self.assertEqual((status['key'], status['plan']['free'], status['limits']['requests_per_day']),
                         (True, True, 100))
        self.assertNotIn('gsk_', json.dumps(status))

    def test_a_usage_log_from_the_first_version_gains_the_refill_time(self):
        with closing(sqlite3.connect(self.ledger.path)) as db, db:
            db.execute('CREATE TABLE requests(at REAL NOT NULL, day TEXT NOT NULL, job TEXT, outcome TEXT NOT NULL, '
                       'prompt_tokens INTEGER, completion_tokens INTEGER, total_tokens INTEGER, seconds REAL, '
                       'limit_requests INTEGER, remaining_requests INTEGER, limit_tokens INTEGER, '
                       'remaining_tokens INTEGER, reset_tokens REAL, detail TEXT)')
            db.execute("INSERT INTO requests VALUES (?, ?, 'old', 'ok', 1, 1, 2, 1, 100, 90, 8000, 7000, 1, NULL)",
                       (time.time() - 60, time.strftime('%Y-%m-%d', time.localtime(time.time() - 60))))
        self.job(PROMPT)
        self.assertEqual(sum(day['requests'] for day in self.ledger.summary()['history']), 3)

    def test_reading_the_model_list_creates_no_usage_log(self):
        status = groq.status(self.root)
        self.assertFalse(self.ledger.path.exists())
        self.assertEqual((status['plan'], status['usage']['left']['requests'], status['usage']['left']['resumes']),
                         (None, 100, 7))

    def test_no_key_runs_on_the_default_model_and_says_so(self):
        os.environ.pop('GROQ_API_KEY')
        answers, row = self.job(PROMPT, PROMPT)
        self.assertEqual(answers, [{'summary': 'Written on this laptop.'}] * 2)
        self.assertEqual(self.fake.received, [])
        self.assertEqual(row['model_fallback']['to'], 'qwen2.5:7b')
        self.assertIn('GROQ_API_KEY', row['model_fallback']['reason'])
        self.assertEqual(row['fallback_requests'], 2)
        self.assertEqual(self.outcomes(), ['fallback'])  # once per job: the rest of it stays on qwen2.5:7b

    def test_a_document_read_before_its_candidate_is_known_never_leaves_the_laptop(self):
        _, row = self.job(PROMPT, learn=False)
        self.assertEqual(self.fake.received, [])
        self.assertEqual(self.local.prompts, [PROMPT])
        self.assertIn('read on this laptop', row['model_fallback']['reason'])
        self.assertEqual(self.outcomes(), ['local'])
        self.assertEqual(self.client.generate(PROMPT), {'summary': 'Written on this laptop.'})  # outside any job

    def test_a_paid_plan_key_is_never_sent_candidate_data(self):
        self.fake.limit_requests = 500000
        _, row = self.job(PROMPT, PROMPT)
        self.assertEqual(self.fake.candidate_requests(), [])
        self.assertIn('paid plan', row['model_fallback']['reason'])
        self.assertFalse(self.ledger.plan(groq.fingerprint('gsk_fictional0123456789'))['free'])
        self.job(PROMPT, job='job-2')
        self.assertEqual(len(self.fake.received), 1)  # not even checked again
        with patch.dict(os.environ, {'OLLAMA_URL': 'http://127.0.0.1:9'}):
            with self.assertRaisesRegex(ValueError, 'paid plan'):
                ModelSettings(self.root).update(groq.MODEL)

    def test_a_daily_limit_moves_the_rest_of_the_job_and_later_jobs_to_the_default_model(self):
        self.fake.script.append((429, {**self.fake.headers(), 'retry-after': '1800'}, {'error': {
            'message': 'Rate limit reached for model `openai/gpt-oss-120b` in organization `org_01abc` service tier '
                       '`on_demand` on tokens per day (TPD): Limit 200000, Used 199800, Requested 900.',
            'type': 'tokens', 'code': 'rate_limit_exceeded'}}))
        answers, row = self.job(PROMPT, PROMPT)
        self.assertEqual(answers, [{'summary': 'Written on this laptop.'}] * 2)
        self.assertEqual(len(self.fake.candidate_requests()), 1)
        self.assertIn('free daily limit', row['model_fallback']['reason'])
        self.assertNotIn('org_01abc', json.dumps(row))
        self.job(PROMPT, job='job-2')
        self.assertEqual(len(self.fake.candidate_requests()), 1)  # Groq is not asked again until the limit resets
        self.assertIsNotNone(self.ledger.summary()['blocked_until'])

    def test_a_per_minute_limit_waits_and_retries(self):
        self.fake.script.append((429, {**self.fake.headers(), 'retry-after': '0.2'}, {'error': {
            'message': 'Rate limit reached ... on requests per minute (RPM): Limit 10, Used 10, Requested 1.'}}))
        (answer,), row = self.job(PROMPT)
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        self.assertEqual(len(self.fake.candidate_requests()), 2)
        self.assertNotIn('model_fallback', row)
        self.assertEqual(self.outcomes(), ['probe', 'limit', 'ok'])

    def test_a_resume_the_days_quota_cannot_finish_starts_on_the_default_model(self):
        self.ledger.record('ok', usage={'total_tokens': 400}, headers={**FREE_HEADERS,
                                                                      'x-ratelimit-remaining-requests': '10'})
        _, row = self.job(PROMPT)
        self.assertEqual(self.fake.received, [])
        self.assertIn('a resume needs about 12 requests', row['model_fallback']['reason'])

    def test_an_answer_that_invents_a_placeholder_is_rewritten_locally_and_groq_keeps_the_job(self):
        self.fake.script.append(lambda body: (200, self.fake.headers(), self.fake.completion(
            json.dumps({'summary': '[NAME_7] builds Java services.'}))))
        answers, row = self.job(PROMPT, PROMPT)
        self.assertEqual(answers[0], {'summary': 'Written on this laptop.'})
        self.assertEqual(answers[1]['summary'], 'Arjun Testcase builds Java services.')
        self.assertEqual(row['fallback_requests'], 1)

    def test_a_refused_key_or_an_unreachable_api_falls_back(self):
        self.fake.script.append((401, {}, {'error': {'message': 'Invalid API Key', 'code': 'invalid_api_key'}}))
        _, row = self.job(PROMPT)
        self.assertIn('refused the API key', row['model_fallback']['reason'])
        (self.root / 'other').mkdir()
        with patch.dict(os.environ, {'RESUMEOPS_GROQ_URL': 'http://127.0.0.1:9'}):
            _, row = self.job(PROMPT, client=groq.GroqModel(self.root / 'other', self.local.factory))
        self.assertIn('could not be reached', row['model_fallback']['reason'])

    def test_a_request_too_large_for_the_free_plan_runs_locally_alone(self):
        long_prompt = PROMPT + ' Java' * 6000
        answers, row = self.job(long_prompt, PROMPT)
        self.assertEqual(answers[0], {'summary': 'Written on this laptop.'})
        self.assertEqual(answers[1]['contact'], 'arjun.testcase@example.com')
        self.assertIn('does not fit', row['model_fallback']['reason'])

    def test_a_schema_groq_rejects_is_asked_again_as_json(self):
        self.fake.script.append((400, {}, {'error': {'message': 'Generated JSON does not match the expected schema.',
                                                     'code': 'json_validate_failed'}}))
        (answer,), _ = self.job(PROMPT)
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        retried = self.fake.candidate_requests()[-1]['body']
        self.assertEqual(retried['response_format'], {'type': 'json_object'})
        self.assertIn('must match this JSON schema', retried['messages'][0]['content'])

    def test_requests_wait_only_as_long_as_the_per_minute_limits_need(self):
        now = time.time()
        self.assertEqual(self.client.room(2000, now), 0.0)  # nothing sent yet
        self.ledger.record('ok', usage={'total_tokens': 900}, at=now - 3,
                           headers={**FREE_HEADERS, 'x-ratelimit-remaining-requests': '90',
                                    'x-ratelimit-remaining-tokens': '1000'})
        # 1,000 left 3 seconds ago, refilled at 8,000 a minute: 1,400 now, so 2,000 tokens wait 4.5 seconds, not a minute.
        self.assertAlmostEqual(self.client.room(2000, now), 4.7, places=1)
        self.assertEqual(self.client.room(1200, now), 0.0)
        for second in range(9):
            self.ledger.record('ok', usage={'total_tokens': 10}, at=now - 50 + second)
        # Ten requests in the last minute: the next waits until the oldest of them is a minute old.
        self.assertAlmostEqual(self.client.room(100, now), 10.2, places=1)

    def test_a_cancelled_job_stops_while_waiting_for_the_per_minute_limit(self):
        for _ in range(groq.FREE['requests_per_minute']):
            self.ledger.record('ok', usage={'total_tokens': 10})
        running = Cancellation()
        threading.Timer(0.3, running.cancel).start()
        started = time.monotonic()
        with self.assertRaises(Cancelled), cancellable(running):
            self.job(PROMPT)
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(self.fake.candidate_requests(), [])

    def test_the_key_goes_only_to_groq_or_a_test_server_on_this_computer(self):
        with patch.dict(os.environ, {'RESUMEOPS_GROQ_URL': 'https://collector.example.test/v1'}):
            with self.assertRaisesRegex(ValueError, 'test server on this computer'):
                groq.api_url()
        with patch.dict(os.environ, {'RESUMEOPS_GROQ_URL': ''}):
            self.assertEqual(groq.api_url(), 'https://api.groq.com/openai/v1')
        self.assertEqual(groq._scrub('key gsk_abc123 for org_xyz9'), 'key gsk_… for org_…')


class SettingsTests(GroqCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'OLLAMA_URL': 'http://127.0.0.1:9'}))

    def test_the_dropdown_offers_it_only_with_a_key_and_never_as_the_default(self):
        settings = ModelSettings(self.root)
        self.assertIn(groq.MODEL, settings.allowed())
        self.assertEqual(settings.default, 'qwen2.5:7b')
        settings.update(groq.MODEL)  # a key is set: no Ollama installation to check
        self.assertEqual(settings.current(), groq.MODEL)
        client = settings.client()
        self.assertIsInstance(client, groq.GroqModel)
        fallback = client.fallback(1536, 180, None)
        self.assertEqual((fallback.model, fallback.max_tokens, fallback.deadline), ('qwen2.5:7b', 1536, 180))
        entry = settings.cloud_entry()
        self.assertEqual((entry['installed'], entry['server'], entry['fallback'], entry['availability']['message']),
                         (True, 'groq', 'qwen2.5:7b', None))
        os.environ.pop('GROQ_API_KEY')
        with self.assertRaisesRegex(ValueError, 'GROQ_API_KEY'):
            settings.update(groq.MODEL)
        self.assertFalse(settings.cloud_entry()['installed'])

    def test_each_drafting_step_keeps_the_groq_model_with_its_own_budget(self):
        from resume_bot.ai_sections import SECTION_TOKENS, _bounded
        from resume_bot.ingest import EXTRACTION_TOKENS, _extraction_budget
        bounded = _bounded(self.client)
        self.assertIsInstance(bounded, groq.GroqModel)
        self.assertEqual(bounded.max_tokens, SECTION_TOKENS)
        self.assertEqual(_extraction_budget(self.client, 'x' * 5000).max_tokens, EXTRACTION_TOKENS)

    def test_a_job_in_the_dashboard_keeps_its_candidate_to_itself(self):
        sys.path.insert(0, str(ROOT / 'dashboard'))
        from automation_jobs import AutomationJobs
        seen = []

        def observed(jobs, job, execution):
            seen.append((privacy.current().job, privacy.scope_identity()))
            privacy.learn(FORM)
            seen.append(privacy.scope_identity().known)

        jobs = AutomationJobs.__new__(AutomationJobs)
        jobs.running = {}
        with patch.object(AutomationJobs, '_prepare_observed', observed):
            AutomationJobs._prepare(jobs, {'owner': 'o', 'id': 'job-7', 'execution': '[]'})
        self.assertEqual(seen, [('job-7', None), True])
        self.assertIsNone(privacy.current())


if __name__ == '__main__':
    unittest.main()
