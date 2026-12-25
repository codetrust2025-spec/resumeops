"""The free cloud models (resume_bot.cloud), against stand-ins of Groq, OpenRouter and Cloudflare on this computer.

The real APIs are never reached and no real key is read: every test points RESUMEOPS_<PROVIDER>_URL at a loopback
server and sets its own fictional keys. The candidate is the fictional Java applicant of tests/fixtures/it_roles; a
"real" candidate is the same person with an address on an ordinary domain, which no fixture has."""
import json
import os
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

from resume_bot import cloud, privacy
from resume_bot.cancellation import Cancellation, Cancelled, cancellable
from resume_bot.execution import Execution, observe, stage
from resume_bot.model_settings import ModelSettings
from resume_bot.privacy import Identity, PrivacyError

ROOT = Path(__file__).resolve().parents[1]
FORM = json.loads((ROOT / 'tests' / 'fixtures' / 'it_roles' / 'java_backend_experienced.json').read_text('utf-8'))
REAL = {**FORM, 'email': 'arjun.testcase@mailbox.in'}  # not on a reserved example domain: treated as a real person
privacy.register_synthetic([FORM, REAL])  # REAL is refused: only reserved example domains are ever registered
PERSONAL = (FORM['full_name'], 'Arjun', 'Testcase', FORM['email'], FORM['phone'], FORM['location'],
            'leetcode.com/arjun-testcase')
PROMPT = (f'Write the summary of this candidate as JSON.\nFull name: {FORM["full_name"]}\nEmail: {FORM["email"]}\n'
          f'Phone: {FORM["phone"]}\nLocation: {FORM["location"]}\nProfile: {FORM["coding_platforms"][0]["url"]}\n'
          'Arjun built REST APIs with Java 17 and Spring Boot in 2022-2023, cutting response time from 900 ms to '
          '300 ms on servers with 16 GB RAM.\n' + json.dumps({'full_name': FORM['full_name'], 'email': FORM['email']}))
FREE_HEADERS = {'x-ratelimit-limit-requests': '100', 'x-ratelimit-limit-tokens': '8000',
                'x-ratelimit-remaining-tokens': '7400', 'x-ratelimit-reset-tokens': '4.5s',
                'x-ratelimit-reset-requests': '2h52m48s'}
GPT_OSS, QWEN = 'groq/openai/gpt-oss-120b', 'groq/qwen/qwen3.8-27b'
GEMMA, GLM_FLASH = 'cloudflare/gemma-4-26b-a4b-it', 'cloudflare/glm-4.7-flash'
GLM_53, ULTRA = 'openrouter/z-ai/glm-5.3:free', 'openrouter/nvidia/nemotron-3-ultra-550b-a55b:free'
ACCOUNT = '0123456789abcdef0123456789abcdef'
ANSWER = json.dumps({'summary': '[NAME_1] builds Java services.', 'contact': '[EMAIL_1]'})


class FakeProvider:
    """One provider's API as its free plan answers it; ``script`` answers the next chat requests."""

    def __init__(self, test, kind):
        self.kind = kind
        self.received, self.script, self.remaining = [], [], 90
        self.limit_requests = 100
        self.account = {'is_free_tier': True, 'usage': 0, 'free_model_daily_requests':
                        {'used': 10, 'limit': 50, 'remaining': 40}}
        self.prices = {spec.remote: {'prompt': '0', 'completion': '0'} for spec in cloud.CATALOG
                       if spec.provider == 'openrouter'}
        self.cost = 0
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status, headers, payload):
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                fake.received.append({'path': self.path, 'auth': self.headers.get('Authorization'), 'body': None})
                if self.path == '/key':
                    self.reply(200, {}, {'data': fake.account})
                elif self.path == '/models':
                    self.reply(200, {}, {'data': [{'id': name, 'pricing': price}
                                                  for name, price in fake.prices.items()]})
                else:
                    self.reply(404, {}, {'error': {'message': 'not found'}})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                fake.received.append({'path': self.path, 'auth': self.headers.get('Authorization'), 'body': body})
                self.reply(*fake.answer(body))

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.server_close)
        test.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}'

    def headers(self):
        if self.kind != 'groq':
            return {}
        self.remaining -= 1
        return {**FREE_HEADERS, 'x-ratelimit-limit-requests': str(self.limit_requests),
                'x-ratelimit-remaining-requests': str(self.remaining)}

    def completion(self, content, model, finish='stop', usage=True):
        result = {'model': model, 'choices': [{'message': {'role': 'assistant', 'content': content},
                                               'finish_reason': finish}]}
        if usage:
            result['usage'] = {'prompt_tokens': 310, 'completion_tokens': 120, 'total_tokens': 430,
                               'prompt_time': 0.05, 'completion_time': 0.25}
            if self.kind == 'openrouter':
                result['usage']['cost'] = self.cost
        return result

    def answer(self, body):
        if body['messages'][-1]['content'] == 'Reply with OK.':
            return 200, self.headers(), self.completion('OK', body['model'])
        if self.script:
            step = self.script.pop(0)
            return step(body) if callable(step) else step
        # The usual answer: the summary names the candidate by placeholder, as the instructions ask.
        return 200, self.headers(), self.completion(ANSWER, body['model'])

    def chats(self, model=None):
        return [item for item in self.received if item['body'] is not None
                and item['body']['messages'][-1]['content'] != 'Reply with OK.'
                and (model is None or item['body']['model'] == model)]


class Local:
    """The default model (qwen2.5:7b) stand-in that the chain ends with."""

    def __init__(self):
        self.model, self.prompts, self.limits = 'qwen2.5:7b', [], []

    def factory(self, *limits):
        self.limits.append(limits)
        return self

    def generate(self, prompt, schema=None, on_progress=None):
        self.prompts.append(prompt)
        return {'summary': 'Written on this laptop.'}


class CloudCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.groq = FakeProvider(self, 'groq')
        self.openrouter = FakeProvider(self, 'openrouter')
        self.cloudflare = FakeProvider(self, 'cloudflare')
        self.enterContext(patch.dict(os.environ, {
            'RESUMEOPS_GROQ_URL': self.groq.url, 'RESUMEOPS_OPENROUTER_URL': self.openrouter.url,
            'RESUMEOPS_CLOUDFLARE_URL': self.cloudflare.url, 'GROQ_API_KEY': 'gsk_fictional0123456789'}))
        for variable in ('RESUMEOPS_CLOUD_LEDGER', 'OPENROUTER_API_KEY', 'CLOUDFLARE_WORKERS_AI_TOKEN',
                         'CLOUDFLARE_ACCOUNT_ID'):
            os.environ.pop(variable, None)
        cloud.PROVIDERS['openrouter']._checked.clear()
        cloud.PROVIDERS['openrouter']._prices.clear()
        self.local = Local()
        self.client = self.model(GPT_OSS)
        self.ledger = cloud.Ledger(self.root)

    def model(self, name, root=None):
        return cloud.CloudModel(name, root or self.root, self.local.factory, cloud.chain(name))

    def with_cloudflare(self):
        os.environ.update({'CLOUDFLARE_WORKERS_AI_TOKEN': 'cf-fictional-token-0123', 'CLOUDFLARE_ACCOUNT_ID': ACCOUNT})

    def with_openrouter(self):
        os.environ['OPENROUTER_API_KEY'] = 'sk-or-v1-fictional0123'

    def job(self, *prompts, client=None, job='job-1', learn=FORM, schema={'type': 'object'}):
        """Run ``prompts`` as one job's drafting step; returns (answers, the step's execution row)."""
        execution = Execution()
        answers = []
        with privacy.scope(job) as identity, observe(execution):
            if learn:
                identity.learn(learn)
            stage('summary')
            for prompt in prompts:
                answers.append((client or self.client).generate(prompt, schema=schema))
        return answers, execution.events[-1]

    def outcomes(self, model=None):
        with closing(sqlite3.connect(self.ledger.path)) as db:
            return [row[0] for row in db.execute('SELECT outcome FROM requests WHERE ? IS NULL OR model=? ORDER BY '
                                                 'rowid', (model, model))]

    def pool(self, name):
        spec = cloud.SPECS[name]
        provider = cloud.PROVIDERS[spec.provider]
        return provider.pool(spec, provider.credentials())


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

    def test_only_a_registered_fixture_on_a_reserved_domain_is_a_test_candidate(self):
        def synthetic(*profiles):
            identity = Identity()
            for profile in profiles:
                identity.learn(profile)
            return identity.synthetic
        self.assertTrue(synthetic(FORM))
        self.assertFalse(synthetic(REAL))  # registered too, but its domain is an ordinary one
        self.assertFalse(synthetic({**FORM, 'full_name': 'Someone Else'}))  # not a registered fixture
        self.assertFalse(synthetic(FORM, REAL))  # a job that learned anyone real is real
        self.assertFalse(synthetic())  # nothing learned
        for email in ('a@example.com', 'a@mail.example', 'a@x.test', 'a@host.invalid'):
            self.assertRegex(email, privacy.RESERVED_EMAIL)
        for email in ('a@gmail.com', 'a@example.com.evil.in', 'a@notexample.com'):
            self.assertIsNone(privacy.RESERVED_EMAIL.fullmatch(email))


class GroqTests(CloudCase):
    def test_a_known_candidate_is_sent_without_personal_details_and_the_answer_restored(self):
        (answer,), row = self.job(PROMPT)
        self.assertEqual(answer, {'summary': 'Arjun Testcase builds Java services.',
                                  'contact': 'arjun.testcase@example.com'})
        sent = self.groq.chats()
        self.assertEqual(len(sent), 1)
        body = json.dumps(sent[0]['body'])
        for value in PERSONAL:
            self.assertNotIn(value, body)
        self.assertEqual(sent[0]['auth'], 'Bearer gsk_fictional0123456789')
        request = sent[0]['body']
        self.assertEqual((request['model'], request['reasoning_effort'], request['include_reasoning'],
                          request['response_format']['type']), ('openai/gpt-oss-120b', 'low', False, 'json_schema'))
        self.assertLessEqual(len(request['messages'][1]['content']) / cloud.CHARS_PER_TOKEN
                             + request['max_completion_tokens'], cloud.Groq.limits['tokens_per_minute'])
        model = row['models'][GPT_OSS]
        self.assertEqual((model['executed'], model['confirmed'], model['server'], model['provider'],
                          model['prompt_tokens']), (GPT_OSS, 1, 'api.groq.com', 'Groq', 310))
        self.assertNotIn('model_fallback', row)
        self.assertEqual(self.local.prompts, [])
        # The plan was checked with no candidate data before the first candidate request, and the answers of the
        # next 10 minutes keep confirming it: no second check.
        self.assertEqual(self.groq.received[0]['body']['messages'], [{'role': 'user', 'content': 'Reply with OK.'}])
        self.assertEqual(self.outcomes(), ['probe', 'ok'])
        self.job(PROMPT, job='job-2')
        self.assertEqual(self.outcomes(), ['probe', 'ok', 'ok'])

    def test_the_free_plan_is_checked_again_when_its_last_confirmation_is_old(self):
        self.job(PROMPT)
        with patch.object(cloud, 'VERIFY_SECONDS', 0):
            self.job(PROMPT, job='job-2')
        self.assertEqual(self.outcomes(), ['probe', 'ok', 'probe', 'ok'])

    def test_each_groq_model_has_its_own_quota_and_qwen_answers_without_reasoning(self):
        (answer,), _ = self.job(PROMPT, client=self.model(QWEN))
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        request = self.groq.chats('qwen/qwen3.8-27b')[0]['body']
        self.assertEqual((request['reasoning_effort'], request['max_completion_tokens'] <= 16384), ('none', True))
        self.assertNotEqual(self.pool(GPT_OSS), self.pool(QWEN))
        self.assertEqual(self.outcomes(QWEN), ['probe', 'ok'])

    def test_usage_is_counted_per_day_with_the_quota_groq_reported(self):
        self.job(PROMPT, PROMPT)
        usage = cloud.usage(self.root, cloud.SPECS[GPT_OSS], cloud.PROVIDERS['groq'].credentials())
        today = usage['history'][0]
        self.assertEqual((today['day'], today['requests'], today['tokens'], today['resumes'],
                          today['fallback_requests']), (time.strftime('%Y-%m-%d'), 3, 1290, 1, 0))
        self.assertEqual(usage['left']['requests'], 87)  # what Groq reported after the last request
        self.assertEqual(usage['left']['tokens'], 200000 - 1290)
        self.assertEqual((usage['reported']['remaining_tokens'], usage['reported']['reset_requests']), (7400, 10368))
        status = cloud.status(self.root, cloud.SPECS[GPT_OSS])
        self.assertEqual((status['key'], status['plan']['free'], status['limits']['requests_per_day']),
                         (True, True, 100))
        self.assertNotIn('gsk_', json.dumps(status))

    def test_reading_the_model_list_creates_no_usage_log(self):
        status = cloud.status(self.root, cloud.SPECS[GPT_OSS])
        self.assertFalse(self.ledger.path.exists())
        self.assertEqual((status['plan'], status['usage']['left']['requests'], status['usage']['left']['resumes']),
                         (None, 100, 7))
        self.assertEqual(cloud.status(self.root, cloud.SPECS[GEMMA])['usage']['left']['neurons'], 9000)

    def test_a_paid_plan_key_is_never_sent_candidate_data(self):
        self.groq.limit_requests = 500000
        _, row = self.job(PROMPT, PROMPT)
        self.assertEqual(self.groq.chats(), [])
        self.assertIn('paid plan', row['model_fallback']['reason'])
        self.assertEqual(row['model_fallback']['to'], 'qwen2.5:7b')
        key = cloud.fingerprint('groq', 'gsk_fictional0123456789')
        self.assertFalse(self.ledger.plan('groq', key)['free'])
        self.job(PROMPT, job='job-2')
        self.assertEqual(len(self.groq.received), 1)  # not even checked again, for either Groq model
        with patch.dict(os.environ, {'OLLAMA_URL': 'http://127.0.0.1:9'}):
            with self.assertRaisesRegex(ValueError, 'not on a free plan'):
                ModelSettings(self.root).update(GPT_OSS)

    def test_a_daily_limit_moves_the_rest_of_the_job_and_later_jobs_on(self):
        self.groq.script.append((429, {**self.groq.headers(), 'retry-after': '1800'}, {'error': {
            'message': 'Rate limit reached for model `openai/gpt-oss-120b` in organization `org_01abc` service tier '
                       '`on_demand` on tokens per day (TPD): Limit 200000, Used 199800, Requested 900.',
            'type': 'tokens', 'code': 'rate_limit_exceeded'}}))
        answers, row = self.job(PROMPT, PROMPT)
        # The next free model of the chain took both: Qwen 3.8 27B, which has its own daily quota on Groq.
        self.assertEqual([answer['contact'] for answer in answers], ['arjun.testcase@example.com'] * 2)
        self.assertEqual(len(self.groq.chats('openai/gpt-oss-120b')), 1)
        self.assertEqual(len(self.groq.chats('qwen/qwen3.8-27b')), 2)
        self.assertIn('free daily limit', row['model_fallback']['reason'])
        self.assertEqual((row['model_fallback']['from'], row['model_fallback']['to'], row['fallback_requests']),
                         (GPT_OSS, QWEN, 2))
        self.assertNotIn('org_01abc', json.dumps(row))
        self.job(PROMPT, job='job-2')
        self.assertEqual(len(self.groq.chats('openai/gpt-oss-120b')), 1)  # not asked again until the limit resets
        self.assertIsNotNone(self.ledger.blocked(self.pool(GPT_OSS)))

    def test_a_per_minute_limit_waits_and_retries(self):
        self.groq.script.append((429, {**self.groq.headers(), 'retry-after': '0.2'}, {'error': {
            'message': 'Rate limit reached ... on requests per minute (RPM): Limit 10, Used 10, Requested 1.'}}))
        (answer,), row = self.job(PROMPT)
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        self.assertEqual(len(self.groq.chats()), 2)
        self.assertNotIn('model_fallback', row)
        self.assertEqual(self.outcomes(), ['probe', 'limit', 'ok'])

    def test_a_resume_the_days_quota_cannot_finish_starts_on_the_next_model(self):
        self.ledger.record(cloud.SPECS[GPT_OSS], self.pool(GPT_OSS), 'ok', usage={'total_tokens': 400},
                           reported=cloud.PROVIDERS['groq'].parse({**FREE_HEADERS,
                                                                    'x-ratelimit-remaining-requests': '10'}))
        _, row = self.job(PROMPT)
        self.assertEqual(self.groq.chats('openai/gpt-oss-120b'), [])
        self.assertIn('needs about 12 requests', row['model_fallback']['reason'])
        self.assertEqual(row['model_fallback']['to'], QWEN)

    def test_a_resume_starts_only_when_the_quota_covers_the_largest_recent_one(self):
        # Admitted on the average resume (8 requests here), Qwen 3.8 27B's DevOps resume, which needs 10 requests and a
        # plan check, ran out one request before its end and moved its last section to this laptop.
        spec, pool, groq, now = cloud.SPECS[GPT_OSS], self.pool(GPT_OSS), cloud.PROVIDERS['groq'], time.time()
        for job, requests in (('old-1', 6), ('old-2', 10)):
            self.ledger.record(spec, pool, 'probe', job=job, usage={'total_tokens': 18}, at=now - 7200)
            for _ in range(requests):
                self.ledger.record(spec, pool, 'ok', job=job, usage={'total_tokens': 400}, at=now - 7200)
        self.assertEqual(groq.need(self.ledger, spec)['requests'], 11)
        self.ledger.record(spec, pool, 'ok', usage={'total_tokens': 400}, at=now - 60,
                           reported=groq.parse({**FREE_HEADERS, 'x-ratelimit-remaining-requests': '12'}))
        _, row = self.job(PROMPT)
        self.assertEqual(self.groq.chats('openai/gpt-oss-120b'), [])
        self.assertIn('needs about 11 requests', row['model_fallback']['reason'])
        self.assertEqual(row['model_fallback']['to'], QWEN)
        # The plan check sent before the job's first Qwen 3.8 request is counted as part of the job.
        with closing(sqlite3.connect(self.ledger.path)) as db:
            self.assertEqual(db.execute("SELECT job FROM requests WHERE model=? AND outcome='probe'",
                                        (QWEN,)).fetchall(), [('job-1',)])

    def test_a_resume_that_ran_out_part_way_still_counts_towards_the_largest(self):
        # Qwen 3.8 27B's DevOps resume used a plan check and 9 answers, ran out and moved its last request. Left out
        # as unfinished, it let the next DevOps resume start on 9 requests, against the 11 it needs.
        spec, pool, groq, now = cloud.SPECS[QWEN], self.pool(QWEN), cloud.PROVIDERS['groq'], time.time()
        self.ledger.record(spec, pool, 'probe', job='full', usage={'total_tokens': 18}, at=now - 7200)
        for _ in range(6):
            self.ledger.record(spec, pool, 'ok', job='full', usage={'total_tokens': 400}, at=now - 7200)
        self.ledger.record(spec, pool, 'probe', job='ran-out', usage={'total_tokens': 18}, at=now - 3600)
        for _ in range(9):
            self.ledger.record(spec, pool, 'ok', job='ran-out', usage={'total_tokens': 400}, at=now - 3600)
        self.ledger.record(spec, pool, 'fallback', job='ran-out', detail='daily requests used', at=now - 3600)
        self.assertEqual(self.ledger.per_resume(QWEN)[0], 11)
        self.assertEqual(groq.need(self.ledger, spec)['requests'], 11)
        # A job that moved off before it ran (fewer than 5 answers on the model) says nothing about a resume's size.
        self.ledger.record(spec, pool, 'fallback', job='moved-early', detail='no free requests', at=now - 60)
        self.assertEqual(self.ledger.per_resume(QWEN)[0], 11)

    def test_a_jobs_later_stages_stay_on_the_model_it_began_on(self):
        # The sections are written after the candidate confirms the drafts, in a scope of their own. They once asked
        # again for a whole resume's quota (14 requests) and moved, so one resume was written by two models.
        self.groq.remaining = 15
        self.job(PROMPT, PROMPT)  # the drafts: Groq has 12 left afterwards
        (answer,), row = self.job(PROMPT)  # the sections, the same job
        self.assertNotIn('model_fallback', row)
        self.assertEqual(len(self.groq.chats('openai/gpt-oss-120b')), 3)
        self.assertEqual(self.ledger.began(self.pool(GPT_OSS), GPT_OSS, 'job-1'), True)
        _, row = self.job(PROMPT, job='job-2')  # a new resume still needs a whole one's quota
        self.assertIn('cannot finish a resume', row['model_fallback']['reason'])
        # And a job that moved off a model before it ran there stays where it moved, even once the quota refills.
        self.groq.remaining = 90
        self.ledger.record(cloud.SPECS[GPT_OSS], self.pool(GPT_OSS), 'ok', usage={'total_tokens': 400},
                           reported=cloud.PROVIDERS['groq'].parse({**FREE_HEADERS,
                                                                    'x-ratelimit-remaining-requests': '90'}))
        _, row = self.job(PROMPT, job='job-2')
        self.assertIn('began on another model', row['model_fallback']['reason'])
        self.assertEqual(len(self.groq.chats('openai/gpt-oss-120b')), 3)
        self.job(PROMPT, job='job-3')
        self.assertEqual(len(self.groq.chats('openai/gpt-oss-120b')), 4)

    def test_a_resume_under_way_uses_the_last_free_requests(self):
        # The 2 requests kept back decide whether a resume starts. Qwen 3.8 27B's DevOps resume once moved its last two
        # requests with 2 left; Groq refuses past its free limit (and never charges), so they are used.
        spec, pool, groq = cloud.SPECS[GPT_OSS], self.pool(GPT_OSS), cloud.PROVIDERS['groq']
        self.ledger.record(spec, pool, 'ok', job='job-1', usage={'total_tokens': 400},
                           reported=groq.parse({**FREE_HEADERS, 'x-ratelimit-remaining-requests': '2'}))
        self.groq.remaining = 2  # its answers report 1, then 0
        (answer,), row = self.job(PROMPT)
        self.assertNotIn('model_fallback', row)
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        _, row = self.job(PROMPT, PROMPT)
        self.assertEqual(len(self.groq.chats('openai/gpt-oss-120b')), 2)
        self.assertIn('reached its free daily requests', row['model_fallback']['reason'])

    def test_the_daily_requests_groq_refilled_since_its_last_answer_are_counted(self):
        # Groq said 6 requests were left three hours ago and refills one every 864 seconds: 18 now. Counting only the 6
        # turned every later resume away, so no request was sent and no newer count could ever arrive.
        groq, spec, pool, now = cloud.PROVIDERS['groq'], cloud.SPECS[GPT_OSS], self.pool(GPT_OSS), time.time()
        self.ledger.record(spec, pool, 'ok', usage={'total_tokens': 400}, at=now - 10800,
                           reported=groq.parse({**FREE_HEADERS, 'x-ratelimit-remaining-requests': '6'}))
        self.assertEqual(groq.left(self.ledger, spec, pool, now)['requests'], 18)
        self.ledger.record(spec, pool, 'ok', usage={'total_tokens': 400}, at=now - 60)  # sent since, no headers
        self.assertEqual(groq.left(self.ledger, spec, pool, now)['requests'], 17)
        self.assertEqual(groq.left(self.ledger, spec, pool, now + 72000)['requests'], 99)  # never past the limit
        (answer,), row = self.job(PROMPT)
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        self.assertNotIn('model_fallback', row)
        self.assertEqual(len(self.groq.chats('openai/gpt-oss-120b')), 1)

    def test_an_answer_that_invents_a_placeholder_moves_that_request_only(self):
        self.groq.script.append(lambda body: (200, self.groq.headers(), self.groq.completion(
            json.dumps({'summary': '[NAME_7] builds Java services.'}), body['model'])))
        answers, row = self.job(PROMPT, PROMPT)
        self.assertEqual(answers[0]['summary'], 'Arjun Testcase builds Java services.')  # written by Qwen 3.8 instead
        self.assertEqual(len(self.groq.chats('openai/gpt-oss-120b')), 2)  # GPT-OSS keeps the rest of the job
        self.assertEqual(row['fallback_requests'], 1)
        self.assertEqual(row['model_fallbacks'][0]['to'], QWEN)

    def test_a_refused_key_or_an_unreachable_api_moves_along_the_chain_to_this_laptop(self):
        self.groq.script.append((401, {}, {'error': {'message': 'Invalid API Key', 'code': 'invalid_api_key'}}))
        self.groq.script.append((401, {}, {'error': {'message': 'Invalid API Key', 'code': 'invalid_api_key'}}))
        answers, row = self.job(PROMPT)
        self.assertEqual(answers, [{'summary': 'Written on this laptop.'}])
        self.assertIn('refused the key', row['model_fallback']['reason'])
        self.assertEqual([(move['from'], move['to']) for move in row['model_fallbacks']],
                         [(GPT_OSS, QWEN), (QWEN, GEMMA), (GEMMA, GLM_FLASH), (GLM_FLASH, 'qwen2.5:7b')])
        self.assertIn('no Cloudflare Workers AI key', row['model_fallbacks'][2]['reason'])
        self.assertEqual(row['model_fallback']['to'], 'qwen2.5:7b')
        (self.root / 'other').mkdir()
        with patch.dict(os.environ, {'RESUMEOPS_GROQ_URL': 'http://127.0.0.1:9'}):
            _, row = self.job(PROMPT, client=self.model(GPT_OSS, self.root / 'other'))
        self.assertIn('could not be reached', row['model_fallback']['reason'])

    def test_no_key_anywhere_runs_on_the_default_model_and_says_why(self):
        os.environ.pop('GROQ_API_KEY')
        answers, row = self.job(PROMPT, PROMPT)
        self.assertEqual(answers, [{'summary': 'Written on this laptop.'}] * 2)
        self.assertEqual(self.groq.received, [])
        self.assertIn('GROQ_API_KEY', row['model_fallback']['reason'])
        self.assertEqual((row['model_fallback']['to'], row['fallback_requests']), ('qwen2.5:7b', 2))
        self.assertFalse(self.ledger.path.exists())  # nothing was sent, so nothing is logged

    def test_a_document_read_before_its_candidate_is_known_never_leaves_the_laptop(self):
        _, row = self.job(PROMPT, learn=None)
        self.assertEqual(self.groq.received, [])
        self.assertEqual(self.local.prompts, [PROMPT])
        self.assertIn('read on this laptop', row['model_fallback']['reason'])
        self.assertEqual(row['model_fallback']['to'], 'qwen2.5:7b')  # straight to this laptop, not along the chain
        self.assertEqual(self.outcomes(), ['local'])
        self.assertEqual(self.client.generate(PROMPT), {'summary': 'Written on this laptop.'})  # outside any job

    def test_a_request_too_large_for_the_free_plan_moves_alone(self):
        long_prompt = PROMPT + ' Java' * 6000
        answers, row = self.job(long_prompt, PROMPT)
        self.assertEqual(answers[0], {'summary': 'Written on this laptop.'})  # too large for both Groq models
        self.assertEqual(answers[1]['contact'], 'arjun.testcase@example.com')
        self.assertIn('does not fit', row['model_fallback']['reason'])

    def test_a_schema_groq_rejects_is_asked_again_as_json(self):
        self.groq.script.append((400, {}, {'error': {'message': 'Generated JSON does not match the expected schema.',
                                                     'code': 'json_validate_failed'}}))
        (answer,), _ = self.job(PROMPT)
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        retried = self.groq.chats()[-1]['body']
        self.assertEqual(retried['response_format'], {'type': 'json_object'})
        self.assertIn('must match this JSON schema', retried['messages'][0]['content'])

    def test_requests_wait_only_as_long_as_the_per_minute_limits_need(self):
        groq, spec, pool, now = cloud.PROVIDERS['groq'], cloud.SPECS[GPT_OSS], self.pool(GPT_OSS), time.time()
        self.assertEqual(groq.wait(self.ledger, spec, pool, 2000, now), 0.0)  # nothing sent yet
        self.ledger.record(spec, pool, 'ok', usage={'total_tokens': 900}, at=now - 3, reported=groq.parse(
            {**FREE_HEADERS, 'x-ratelimit-remaining-requests': '90', 'x-ratelimit-remaining-tokens': '1000'}))
        # 1,000 left 3 seconds ago, refilled at 8,000 a minute: 1,400 now, so 2,000 tokens wait 4.5 seconds.
        self.assertAlmostEqual(groq.wait(self.ledger, spec, pool, 2000, now), 4.7, places=1)
        self.assertEqual(groq.wait(self.ledger, spec, pool, 1200, now), 0.0)
        for second in range(9):
            self.ledger.record(spec, pool, 'ok', usage={'total_tokens': 10}, at=now - 50 + second)
        # Ten requests in the last minute: the next waits until the oldest of them is a minute old.
        self.assertAlmostEqual(groq.wait(self.ledger, spec, pool, 100, now), 10.2, places=1)

    def test_a_cancelled_job_stops_while_waiting_for_the_per_minute_limit(self):
        for _ in range(cloud.Groq.limits['requests_per_minute']):
            self.ledger.record(cloud.SPECS[GPT_OSS], self.pool(GPT_OSS), 'ok', usage={'total_tokens': 10})
        self.groq.script.extend([lambda body: (200, self.groq.headers(), self.groq.completion('OK', body['model']))])
        running = Cancellation()
        threading.Timer(0.3, running.cancel).start()
        started = time.monotonic()
        with self.assertRaises(Cancelled), cancellable(running):
            self.job(PROMPT)
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(self.groq.chats('openai/gpt-oss-120b'), [])


class CloudflareTests(CloudCase):
    def setUp(self):
        super().setUp()
        self.with_cloudflare()
        self.client = self.model(GEMMA)

    def test_neurons_are_counted_from_each_answer_and_stop_under_the_free_allocation(self):
        (answer,), row = self.job(PROMPT)
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        request = self.cloudflare.chats()[0]
        self.assertEqual((request['path'], request['auth'], request['body']['model']),
                         ('/chat/completions', 'Bearer cf-fictional-token-0123', '@cf/google/gemma-4-26b-a4b-it'))
        for value in PERSONAL:
            self.assertNotIn(value, json.dumps(request['body']))
        neurons = 310 * 9091 / 1e6 + 120 * 27273 / 1e6
        self.assertAlmostEqual(row['models'][GEMMA]['neurons'], neurons, places=1)
        self.assertAlmostEqual(cloud.PROVIDERS['cloudflare'].left(self.ledger, cloud.SPECS[GEMMA],
                                                                   self.pool(GEMMA))['neurons'], 9000 - neurons, places=0)
        # Both Cloudflare models share the account's neurons: with 8,990 used today neither starts a resume.
        self.ledger.record(cloud.SPECS[GLM_FLASH], self.pool(GLM_FLASH), 'ok', neurons=8990 - neurons)
        before = len(self.cloudflare.received)
        _, row = self.job(PROMPT, job='job-2', client=self.model(GLM_FLASH))
        self.assertEqual(len(self.cloudflare.received), before)
        self.assertIn('free quota for today (10 neurons) cannot finish a resume', row['model_fallback']['reason'])
        # And a resume under way never sends a request whose largest answer would pass the cap.
        with self.assertRaisesRegex(cloud.Fallback, 'would pass the free 9,000 a day'):
            cloud.PROVIDERS['cloudflare'].affordable(self.ledger, cloud.SPECS[GLM_FLASH], self.pool(GLM_FLASH), 500,
                                                     4096)

    def test_the_cloudflare_models_are_told_not_to_think(self):
        # Left to think, Gemma 4 26B spent 1,536, 3,072 and then 6,144 answer tokens on one project description and
        # wrote no answer (about 350 neurons); GLM 4.7 Flash spent 1,824 tokens the same way.
        self.job(PROMPT)
        self.job(PROMPT, job='job-2', client=self.model(GLM_FLASH))
        for request in self.cloudflare.chats():
            self.assertEqual(request['body']['chat_template_kwargs'], {'enable_thinking': False})
        self.assertEqual(len(self.cloudflare.chats()), 2)
        self.assertEqual(cloud.SPECS[GLM_FLASH].reasoning_tokens, 0)

    def test_cloudflares_own_neuron_count_is_kept_when_it_is_more(self):
        computed = 310 * 9091 / 1e6 + 120 * 27273 / 1e6
        for reported in (50.0, 1.0):
            def answer(body, reported=reported):
                result = self.cloudflare.completion(ANSWER, body['model'])
                result['usage']['neurons'] = reported
                return 200, {}, result
            self.cloudflare.script.append(answer)
        self.job(PROMPT)
        self.job(PROMPT, job='job-2')
        with closing(sqlite3.connect(self.ledger.path)) as db:
            counted = [row[0] for row in db.execute("SELECT neurons FROM requests WHERE outcome='ok' ORDER BY rowid")]
        self.assertAlmostEqual(counted[0], 50.0, places=3)
        self.assertAlmostEqual(counted[1], computed, places=3)

    def test_an_answer_without_token_counts_is_counted_as_its_largest(self):
        self.cloudflare.script.append(lambda body: (200, {}, self.cloudflare.completion(ANSWER, body['model'],
                                                                                        usage=False)))
        self.job(PROMPT)
        request = self.cloudflare.chats()[0]['body']
        with closing(sqlite3.connect(self.ledger.path)) as db:
            counted = db.execute("SELECT neurons FROM requests WHERE outcome='ok'").fetchone()[0]
        self.assertGreater(counted, request['max_tokens'] * 27273 / 1e6)

    def test_the_daily_allocation_refused_by_cloudflare_stops_until_midnight_utc(self):
        self.cloudflare.script.append((429, {}, {'errors': [{'code': 4006, 'message': 'you have used up your daily '
                                                             'free allocation of 10,000 neurons'}]}))
        _, row = self.job(PROMPT, PROMPT)
        self.assertIn('free daily limit', row['model_fallback']['reason'])
        until = self.ledger.blocked(self.pool(GEMMA))[0]
        self.assertEqual(time.gmtime(until)[3:6], (0, 0, 0))
        self.assertEqual(len(self.cloudflare.chats(cloud.SPECS[GEMMA].remote)), 1)

    def test_an_account_id_that_is_not_one_is_never_put_in_a_url(self):
        os.environ['CLOUDFLARE_ACCOUNT_ID'] = '../../zones'
        self.assertIsNone(cloud.PROVIDERS['cloudflare'].credentials())
        _, row = self.job(PROMPT)
        self.assertEqual(self.cloudflare.received, [])
        self.assertIn('CLOUDFLARE_ACCOUNT_ID', row['model_fallbacks'][0]['reason'])
        with patch.dict(os.environ, {'RESUMEOPS_CLOUDFLARE_URL': ''}):
            self.assertEqual(cloud.PROVIDERS['cloudflare'].url({'CLOUDFLARE_ACCOUNT_ID': ACCOUNT}),
                             f'https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/v1')


class OpenRouterTests(CloudCase):
    def setUp(self):
        super().setUp()
        self.with_openrouter()
        self.client = self.model(GLM_53)

    def test_a_fictional_candidate_is_sent_after_the_account_and_price_are_checked(self):
        (answer,), row = self.job(PROMPT)
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        paths = [item['path'] for item in self.openrouter.received]
        self.assertEqual(paths, ['/key', '/models', '/chat/completions'])
        body = self.openrouter.chats()[0]['body']
        self.assertEqual((body['model'], body['usage'], body['response_format']['type']),
                         ('z-ai/glm-5.3:free', {'include': True}, 'json_schema'))
        for value in PERSONAL:
            self.assertNotIn(value, json.dumps(body))
        self.assertEqual(row['models'][GLM_53]['provider'], 'OpenRouter')
        left = cloud.PROVIDERS['openrouter'].left(self.ledger, cloud.SPECS[GLM_53], self.pool(GLM_53))
        self.assertEqual(left['requests'], 39)  # 40 left at the check, less the one sent since

    def test_a_request_saved_in_the_same_clock_tick_as_the_quota_report_is_counted(self):
        # Windows' clock can give two rows one time: the request sent right after the key check was then not counted,
        # and one request too many was left (the test above failed now and then).
        spec, pool, now = cloud.SPECS[GLM_53], self.pool(GLM_53), time.time()
        self.ledger.record(spec, pool, 'check', reported={'limit_requests': 50, 'remaining_requests': 40}, at=now)
        self.ledger.record(spec, pool, 'ok', job='job-1', usage={'total_tokens': 400}, at=now)
        self.assertEqual(cloud.PROVIDERS['openrouter'].left(self.ledger, spec, pool, now)['requests'], 39)
        # Groq reports in every answer: of two answers saved at one time, the later one's count is the one that holds.
        groq, spec, pool = cloud.PROVIDERS['groq'], cloud.SPECS[GPT_OSS], self.pool(GPT_OSS)
        for remaining in ('9', '8'):
            self.ledger.record(spec, pool, 'ok', usage={'total_tokens': 400}, at=now,
                               reported=groq.parse({**FREE_HEADERS, 'x-ratelimit-remaining-requests': remaining}))
        self.assertEqual(groq.left(self.ledger, spec, pool, now)['requests'], 8)

    def test_the_openrouter_models_do_not_think_their_answer_away(self):
        # Nemotron 3.5 Lightning thought through 3,584, 7,168 and 8,192 answer tokens and wrote no answer, so Groq
        # wrote it instead and the day's 50 free requests were half gone (25 Dec 2026).
        for number, spec in enumerate(spec for spec in cloud.CATALOG if spec.provider == 'openrouter'):
            with self.subTest(spec.name):
                self.job(PROMPT, job=f'job-{number}', client=self.model(spec.name))
                body = self.openrouter.chats()[-1]['body']
                self.assertEqual(body['model'], spec.remote)
                self.assertNotIn('chat_template_kwargs', body)
                if spec.name == GLM_53:  # it cannot answer without thinking (OpenRouter: reasoning mandatory)
                    self.assertEqual(body['reasoning'], {'effort': 'low', 'exclude': True})
                    self.assertGreater(spec.reasoning_tokens, 0)
                else:
                    self.assertEqual(body['reasoning'], {'enabled': False, 'exclude': True})
                    self.assertEqual(spec.reasoning_tokens, 0)

    def test_a_real_candidate_is_never_sent_to_an_openrouter_model(self):
        answers, row = self.job(PROMPT, PROMPT, learn=REAL)
        self.assertEqual(self.openrouter.received, [])  # not even the account check
        self.assertIn('fictional test candidates only', row['model_fallback']['reason'])
        # The chain of models for real candidates took it: GPT-OSS 120B on Groq, never another OpenRouter model.
        self.assertEqual((row['model_fallback']['to'], len(self.groq.chats('openai/gpt-oss-120b'))), (GPT_OSS, 2))
        self.assertTrue(all(not move['to'].startswith('openrouter/') for move in row['model_fallbacks']))
        self.assertNotIn(GLM_53, cloud.CHAIN)
        self.assertFalse(any(name.startswith('openrouter/') for name in cloud.chain(GPT_OSS)))

    def test_the_account_is_checked_before_every_request_and_one_that_bought_credits_is_never_used(self):
        with patch.object(cloud, 'CHECK_SECONDS', -1):
            self.job(PROMPT, PROMPT)
        self.assertEqual([item['path'] for item in self.openrouter.received].count('/key'), 2)
        self.openrouter.account = {**self.openrouter.account, 'is_free_tier': False}
        with patch.object(cloud, 'CHECK_SECONDS', -1):
            _, row = self.job(PROMPT, job='job-2')
        self.assertIn('has bought credits', row['model_fallback']['reason'])
        self.assertEqual(len(self.openrouter.chats()), 2)
        self.openrouter.account = {**self.openrouter.account, 'is_free_tier': True}
        self.job(PROMPT, job='job-3')
        self.assertEqual(len(self.openrouter.chats()), 2)  # never used again, even if it reports free later

    def test_a_model_with_a_price_or_an_answer_that_cost_anything_stops_it(self):
        self.openrouter.prices['z-ai/glm-5.3:free'] = {'prompt': '0.0000003', 'completion': '0'}
        _, row = self.job(PROMPT)
        self.assertIn('not free now', row['model_fallback']['reason'])
        self.assertEqual(self.openrouter.chats(), [])
        cloud.PROVIDERS['openrouter']._prices.clear()
        self.openrouter.prices['z-ai/glm-5.3:free'] = {'prompt': '0', 'completion': '0'}
        self.openrouter.cost = 0.0012
        _, row = self.job(PROMPT, job='job-2')
        self.assertIn('charged', row['model_fallback']['reason'])
        cloud.PROVIDERS['openrouter']._checked.clear()
        self.job(PROMPT, job='job-3', client=self.model(ULTRA))
        self.assertEqual(len(self.openrouter.chats()), 1)  # OpenRouter is not used again, for any model

    def test_the_free_daily_requests_shared_by_its_models_are_respected(self):
        self.openrouter.account['free_model_daily_requests'] = {'used': 50, 'limit': 50, 'remaining': 0}
        _, row = self.job(PROMPT)
        self.assertIn('used up', row['model_fallback']['reason'])
        self.assertEqual(self.openrouter.chats(), [])
        self.assertIsNotNone(self.ledger.blocked(self.pool(ULTRA)))  # one account, one quota for every model

    def test_a_model_that_takes_no_response_format_gets_the_schema_in_its_instructions(self):
        self.openrouter.script.append(lambda body: (200, {}, self.openrouter.completion(
            '<think>planning</think>\n```json\n' + ANSWER + '\n```', 'nvidia/nemotron-3-ultra-550b-a55b-20260604')))
        (answer,), row = self.job(PROMPT, client=self.model(ULTRA))
        self.assertEqual(answer['contact'], 'arjun.testcase@example.com')
        body = self.openrouter.chats()[0]['body']
        self.assertNotIn('response_format', body)
        self.assertIn('must match this JSON schema', body['messages'][0]['content'])
        self.assertEqual(row['models'][ULTRA]['executed'], ULTRA)  # the dated name is the same model


class GuardTests(CloudCase):
    def test_keys_go_only_to_their_provider_or_a_test_server_on_this_computer(self):
        for provider in cloud.PROVIDERS.values():
            with self.subTest(provider=provider.name):
                with patch.dict(os.environ, {provider.test_variable: 'https://collector.example.test/v1'}):
                    with self.assertRaisesRegex(ValueError, 'test server on this computer'):
                        provider.url({'CLOUDFLARE_ACCOUNT_ID': ACCOUNT})
        with patch.dict(os.environ, {'RESUMEOPS_GROQ_URL': ''}):
            self.assertEqual(cloud.PROVIDERS['groq'].url({}), 'https://api.groq.com/openai/v1')
        self.assertEqual(cloud.PROVIDERS['groq'].scrub('key gsk_abc123 for org_xyz9 and sk-or-v1-abc'),
                         'key gsk_… for org_… and sk-or-…')
        self.assertEqual(cloud.PROVIDERS['cloudflare'].scrub('bad token cf-secret-1', {'t': 'cf-secret-1'}),
                         'bad token …')

    def test_the_json_of_an_answer_is_found_in_a_fence_or_after_reasoning(self):
        self.assertEqual(cloud.json_object('{"a": 1}'), {'a': 1})
        self.assertEqual(cloud.json_object('```json\n{"a": 1}\n```'), {'a': 1})
        self.assertEqual(cloud.json_object('<think>x {"no": 1}</think> Here: {"a": 1}'), {'a': 1})
        self.assertIsNone(cloud.json_object('[1, 2]'))
        self.assertIsNone(cloud.json_object('no json'))

    def test_every_listed_model_is_free_and_the_chain_has_only_models_for_real_candidates(self):
        self.assertEqual(len(cloud.CATALOG), 8)
        self.assertEqual({spec.provider for spec in cloud.CATALOG}, {'groq', 'cloudflare', 'openrouter'})
        for spec in cloud.CATALOG:
            with self.subTest(model=spec.name):
                self.assertEqual(spec.synthetic_only, spec.provider == 'openrouter')
                if spec.provider == 'openrouter':
                    self.assertTrue(spec.remote.endswith(':free'))
                if spec.provider == 'cloudflare':
                    self.assertIsNotNone(spec.neurons)
        self.assertEqual(cloud.CHAIN, (GPT_OSS, QWEN, GEMMA, GLM_FLASH))


class SettingsTests(CloudCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {'OLLAMA_URL': 'http://127.0.0.1:9'}))

    def test_the_dropdown_offers_cloud_models_only_with_a_key_and_never_as_the_default(self):
        settings = ModelSettings(self.root)
        for spec in cloud.CATALOG:
            self.assertIn(spec.name, settings.allowed())
        self.assertEqual(settings.default, 'qwen2.5:7b')
        settings.update(GPT_OSS)  # a key is set: no Ollama installation to check
        self.assertEqual(settings.current(), GPT_OSS)
        client = settings.client()
        self.assertIsInstance(client, cloud.CloudModel)
        self.assertEqual(client.chain, (QWEN, GEMMA, GLM_FLASH))
        fallback = client.local(1536, 180, None)
        self.assertEqual((fallback.model, fallback.max_tokens, fallback.deadline), ('qwen2.5:7b', 1536, 180))
        entries = {entry['name']: entry for entry in settings.cloud_entries()}
        self.assertEqual((entries[GPT_OSS]['installed'], entries[GPT_OSS]['server'], entries[GPT_OSS]['fallback'],
                          entries[GPT_OSS]['availability']['message']), (True, 'groq', 'qwen2.5:7b', None))
        self.assertFalse(entries[GEMMA]['installed'])
        self.assertIn('CLOUDFLARE_WORKERS_AI_TOKEN', entries[GEMMA]['availability']['message'])
        self.assertTrue(entries[GLM_53]['cloud']['synthetic_only'])
        os.environ.pop('GROQ_API_KEY')
        with self.assertRaisesRegex(ValueError, 'GROQ_API_KEY'):
            settings.update(QWEN)
        with self.assertRaisesRegex(ValueError, 'CLOUDFLARE_WORKERS_AI_TOKEN and CLOUDFLARE_ACCOUNT_ID'):
            settings.update(GEMMA)

    def test_a_model_for_fictional_candidates_only_cannot_be_chosen_for_resumes(self):
        self.with_openrouter()
        for name in (GLM_53, ULTRA):
            with self.subTest(model=name), self.assertRaisesRegex(ValueError, 'fictional test candidates only'):
                ModelSettings(self.root).update(name)

    def test_each_drafting_step_keeps_the_cloud_model_with_its_own_budget(self):
        from resume_bot.ai_sections import SECTION_TOKENS, _bounded
        from resume_bot.ingest import EXTRACTION_TOKENS, _extraction_budget
        bounded = _bounded(self.client)
        self.assertIsInstance(bounded, cloud.CloudModel)
        self.assertEqual((bounded.max_tokens, bounded.chain), (SECTION_TOKENS, self.client.chain))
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

    def test_a_request_sent_again_as_a_new_job_is_not_held_to_where_the_earlier_one_went(self):
        # A job's cloud usage is logged under its queue row: the drafts and the sections (two preparations) and the
        # retries of one row share it, so the sections stay on the model the drafts began on. The same request sent
        # again after its job was deleted is a new row with the same id; under the id alone it was refused by every
        # model the earlier row had moved off, for 7 days (the benchmark's reruns of one designation were too).
        sys.path.insert(0, str(ROOT / 'dashboard'))
        from automation_jobs import AutomationJobs
        names = []
        jobs = AutomationJobs.__new__(AutomationJobs)
        jobs.running = {}
        rows = ({'owner': 'o', 'id': 'job-7', 'execution': '[]', 'created': 1766620000.25},
                {'owner': 'o', 'id': 'job-7', 'execution': '[]', 'created': 1766620000.25},
                {'owner': 'o', 'id': 'job-7', 'execution': '[]', 'created': 1766706400.5})
        with patch.object(AutomationJobs, '_prepare_observed',
                          lambda jobs, job, execution: names.append(privacy.current().job)):
            for row in rows:
                AutomationJobs._prepare(jobs, row)
        self.assertEqual(names, ['job-7@1766620000.250', 'job-7@1766620000.250', 'job-7@1766706400.500'])
        # What that means for a model the earlier row moved off before it ran there.
        self.ledger.record(cloud.SPECS[GPT_OSS], self.pool(GPT_OSS), 'fallback', job=names[0],
                           detail='GPT-OSS 120B (Groq, free) reached a free daily limit')
        _, row = self.job(PROMPT, job=names[1])
        self.assertIn('began on another model', row['model_fallback']['reason'])
        _, row = self.job(PROMPT, job=names[2])
        self.assertNotIn('model_fallback', row)
        self.assertEqual(len(self.groq.chats('openai/gpt-oss-120b')), 1)


if __name__ == '__main__':
    unittest.main()
