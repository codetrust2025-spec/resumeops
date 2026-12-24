"""GPT-OSS 120B on Groq's free plan: the one ResumeOps model that runs off this laptop.

It is an option in the model dropdown, never the default. A resume on it works like one on any other model, with
these rules:

* Key: GROQ_API_KEY, from this process's environment or, on Windows, the account's user environment variables (so a
  key set after the dashboard started is used without restarting it). It is never written to a file, a log, a job
  record or a page, and it is sent only to api.groq.com.
* Free plan only: before candidate facts are first sent with a key, and in every answer, ResumeOps reads the limits
  Groq reports for the key's organization. Limits above the free plan's mean a paid plan: the key is not used again
  (a free-plan organization has no payment method, so Groq cannot charge it).
* Limits: the free plan allows 10 requests and 8,000 tokens a minute, and 100 requests and 200,000 tokens a day
  (console.groq.com/docs/rate-limits, December 2026). Requests wait for the per-minute limits; a resume that the
  day's remaining requests or tokens cannot finish runs on the default model from the start, and a daily limit
  reached part-way moves the rest of the job there.
* Fallback: no key, a paid plan, a daily limit, a refused or failed request, or a request too large for the free plan
  runs on the default model (qwen2.5:7b) instead. It is never silent: the job's record names both models and the
  reason, and the usage log counts it.
* Privacy: only a job whose candidate is known sends anything (resume_bot.privacy): the name, contact details, links
  and identity numbers are replaced by placeholders first and restored in the answer. Reading an uploaded resume
  (before the candidate is known) always runs on this laptop.
* Usage: every request is logged in .resumeops-groq-usage.sqlite in the workspace (no prompts, no answers, no
  candidate data): requests, tokens, the remaining quota Groq reported, and the resumes it wrote, per day.
"""
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from . import cancellation, privacy
from .execution import active_stage, total

MODEL = 'groq/openai/gpt-oss-120b'  # the name in the dropdown and in job records
GROQ_MODEL = 'openai/gpt-oss-120b'  # Groq's own name
LABEL = 'GPT-OSS 120B (Groq free plan)'
LICENSE = 'Apache-2.0'
API = 'https://api.groq.com/openai/v1'
HOST = 'api.groq.com'
KEY_VARIABLE = 'GROQ_API_KEY'
# Groq's Free plan for openai/gpt-oss-120b. Its Developer (paid) plan reports 1,000 requests a minute, 500,000 a day
# and 250,000 tokens a minute for the same model.
FREE = {'requests_per_minute': 10, 'requests_per_day': 100, 'tokens_per_minute': 8000, 'tokens_per_day': 200000}
# Never planned for: another program on the same key, or a count that differs a little from Groq's.
RESERVE_REQUESTS = 2
RESERVE_TOKENS = 4000
# What a resume needs until this laptop has measured it: 7-12 requests of 350-2,100 characters each for the 13
# fictional IT applications on qwen2.5:7b (24 Dec 2026), plus GPT-OSS's reasoning tokens.
RESUME_REQUESTS = 12
RESUME_TOKENS = 25000
REASONING = 'low'  # GPT-OSS reasons before answering; low keeps the reasoning tokens (counted as output) small
REASONING_TOKENS = 1024  # allowed for that reasoning on top of the step's answer
MIN_ANSWER_TOKENS = 768
CHARS_PER_TOKEN = 3.2  # conservative for English and JSON with gpt-oss's tokenizer
PLAN_CHECK_SECONDS = 6 * 3600
MAX_WAIT = 180  # seconds one request may wait for the per-minute limits
TIMEOUT = 120
LEDGER = '.resumeops-groq-usage.sqlite'
SYSTEM = ('You are the writing model of a resume tool. Answer with exactly one JSON object and nothing else. '
          'Personal details are withheld and written as placeholders such as [NAME_1], [EMAIL_1], [PHONE_1], '
          '[LINK_1], [LOCATION_1], [ID_1] or [PERSONAL_1]: copy a placeholder exactly when it is needed, never '
          'change its number, never invent one and never guess what it stands for.')


class Fallback(Exception):
    """This request runs on the default model instead. ``sticky``: so does the rest of the job."""

    def __init__(self, reason, sticky=True, outcome='fallback'):
        super().__init__(reason)
        self.sticky = sticky
        self.outcome = outcome


def is_groq(name):
    return name == MODEL


def api_url():
    """Groq's API, or (tests only) a server on this computer. Anything else would receive the key: refused."""
    configured = (os.environ.get('RESUMEOPS_GROQ_URL') or '').rstrip('/')
    if not configured:
        return API
    parts = urlsplit(configured)
    if parts.scheme == 'http' and parts.hostname in ('127.0.0.1', 'localhost', '::1'):
        return configured
    if configured == API:
        return API
    raise ValueError('RESUMEOPS_GROQ_URL may only name a test server on this computer.')


def api_key():
    """The Groq key, or None. A test server (RESUMEOPS_GROQ_URL) gets only the process's own variable."""
    key = (os.environ.get(KEY_VARIABLE) or '').strip()
    if not key and os.name == 'nt' and not os.environ.get('RESUMEOPS_GROQ_URL'):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as handle:
                key = str(winreg.QueryValueEx(handle, KEY_VARIABLE)[0] or '').strip()
        except OSError:
            key = ''
    return key or None


def fingerprint(key):
    """Which key a plan check belongs to, without the key: a different key is checked again."""
    return hashlib.sha256(('resumeops-groq\0' + key).encode()).hexdigest()[:16]


def _scrub(text):
    text = re.sub(r'gsk_[A-Za-z0-9]+', 'gsk_…', str(text))
    return re.sub(r'org_[A-Za-z0-9]+', 'org_…', text)[:300]


def _seconds(value):
    """Groq's durations: "2m59.56s", "7.66s", "120ms" or plain seconds."""
    if value is None:
        return None
    text = str(value).strip()
    try:
        return float(text)
    except ValueError:
        pass
    found = re.fullmatch(r'(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m(?!s))?(?:(\d+(?:\.\d+)?)s)?(?:(\d+(?:\.\d+)?)ms)?',
                         text)
    if not found or not any(found.groups()):
        return None
    hours, minutes, seconds, millis = (float(part or 0) for part in found.groups())
    return hours * 3600 + minutes * 60 + seconds + millis / 1000


def _int(value):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


class Ledger:
    """The Groq usage log of one workspace, shared by the dashboard and the watcher (SQLite, one row a request)."""

    def __init__(self, root):
        # RESUMEOPS_GROQ_LEDGER: another log (quality_benchmark.py keeps its own, beside its results).
        self.path = Path(os.environ.get('RESUMEOPS_GROQ_LEDGER') or Path(root) / LEDGER)
        self.lock = threading.Lock()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE IF NOT EXISTS requests(at REAL NOT NULL, day TEXT NOT NULL, job TEXT, '
                   'outcome TEXT NOT NULL, prompt_tokens INTEGER, completion_tokens INTEGER, total_tokens INTEGER, '
                   'seconds REAL, limit_requests INTEGER, remaining_requests INTEGER, limit_tokens INTEGER, '
                   'remaining_tokens INTEGER, reset_tokens REAL, detail TEXT)')
        if 'reset_requests' not in {row[1] for row in db.execute('PRAGMA table_info(requests)')}:
            db.execute('ALTER TABLE requests ADD COLUMN reset_requests REAL')  # how long until the day's quota is full
        db.execute('CREATE INDEX IF NOT EXISTS requests_at ON requests(at)')
        db.execute('CREATE TABLE IF NOT EXISTS plan(key TEXT PRIMARY KEY, checked REAL NOT NULL, free INTEGER NOT NULL, '
                   'limit_requests INTEGER, limit_tokens INTEGER, detail TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS blocked(until REAL NOT NULL, reason TEXT)')
        return db

    def record(self, outcome, job=None, usage=None, seconds=None, headers=None, detail=None, at=None):
        at = time.time() if at is None else at
        usage = usage or {}
        headers = headers or {}
        with self.lock, closing(self.connect()) as db, db:
            db.execute('INSERT INTO requests (at, day, job, outcome, prompt_tokens, completion_tokens, total_tokens, '
                       'seconds, limit_requests, remaining_requests, limit_tokens, remaining_tokens, reset_tokens, '
                       'detail, reset_requests) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (
                at, time.strftime('%Y-%m-%d', time.localtime(at)), job, outcome,
                _int(usage.get('prompt_tokens')), _int(usage.get('completion_tokens')),
                _int(usage.get('total_tokens')), None if seconds is None else round(seconds, 3),
                _int(headers.get('x-ratelimit-limit-requests')), _int(headers.get('x-ratelimit-remaining-requests')),
                _int(headers.get('x-ratelimit-limit-tokens')), _int(headers.get('x-ratelimit-remaining-tokens')),
                _seconds(headers.get('x-ratelimit-reset-tokens')), None if detail is None else _scrub(detail),
                _seconds(headers.get('x-ratelimit-reset-requests'))))

    def block(self, until, reason):
        with self.lock, closing(self.connect()) as db, db:
            db.execute('INSERT INTO blocked VALUES (?,?)', (until, _scrub(reason)))

    def blocked(self, now=None):
        now = time.time() if now is None else now
        with closing(self.connect()) as db:
            row = db.execute('SELECT until, reason FROM blocked WHERE until > ? ORDER BY until DESC LIMIT 1',
                             (now,)).fetchone()
        return row

    def plan(self, key):
        with closing(self.connect()) as db:
            row = db.execute('SELECT checked, free, limit_requests, limit_tokens, detail FROM plan WHERE key=?',
                             (key,)).fetchone()
        return None if row is None else dict(zip(('checked', 'free', 'limit_requests', 'limit_tokens', 'detail'), row))

    def save_plan(self, key, free, limit_requests, limit_tokens, detail=None):
        with self.lock, closing(self.connect()) as db, db:
            db.execute('INSERT OR REPLACE INTO plan VALUES (?,?,?,?,?,?)',
                       (key, time.time(), int(bool(free)), limit_requests, limit_tokens, detail))

    def window(self, seconds, now=None):
        """(requests sent to Groq, tokens they used) in the last ``seconds``."""
        now = time.time() if now is None else now
        with closing(self.connect()) as db:
            requests, tokens = db.execute(
                "SELECT COUNT(*), COALESCE(SUM(total_tokens),0) FROM requests WHERE at > ? AND "
                "outcome IN ('ok','probe','retry','limit')", (now - seconds,)).fetchone()
        return requests, tokens

    def last_headers(self, seconds=86400, now=None):
        now = time.time() if now is None else now
        with closing(self.connect()) as db:
            row = db.execute('SELECT at, limit_requests, remaining_requests, limit_tokens, remaining_tokens, '
                             'reset_tokens, reset_requests FROM requests WHERE remaining_requests IS NOT NULL AND '
                             'at > ? ORDER BY at DESC LIMIT 1', (now - seconds,)).fetchone()
        return None if row is None else dict(zip(('at', 'limit_requests', 'remaining_requests', 'limit_tokens',
                                                  'remaining_tokens', 'reset_tokens', 'reset_requests'), row))

    def left(self, now=None):
        """(requests, tokens) the free plan has left for the next 24 hours. Requests: what Groq last reported, less
        what was sent since (or the local count when Groq has not answered for a day); tokens: the local count of the
        last 24 hours (Groq reports no daily token figure)."""
        now = time.time() if now is None else now
        requests, tokens = self.window(86400, now)
        reported = self.last_headers(now=now)
        requests_left = FREE['requests_per_day'] - requests
        if reported is not None:
            with closing(self.connect()) as db:
                since = db.execute("SELECT COUNT(*) FROM requests WHERE at > ? AND outcome IN ('ok','probe','retry',"
                                   "'limit')", (reported['at'],)).fetchone()[0]
            requests_left = min(FREE['requests_per_day'], reported['remaining_requests'] - since)
        return max(0, requests_left), max(0, FREE['tokens_per_day'] - tokens)

    def per_resume(self, days=7, now=None):
        """(requests, tokens) a resume needed on Groq lately: the average of jobs that ran fully on it."""
        now = time.time() if now is None else now
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT COUNT(*), COALESCE(SUM(total_tokens),0) FROM requests WHERE at > ? AND job IS NOT NULL AND "
                "outcome='ok' AND job NOT IN (SELECT job FROM requests WHERE job IS NOT NULL AND outcome='fallback') "
                "GROUP BY job HAVING COUNT(*) >= 5", (now - days * 86400,)).fetchall()
        if not rows:
            return RESUME_REQUESTS, RESUME_TOKENS
        return (max(RESUME_REQUESTS // 2, round(sum(row[0] for row in rows) / len(rows))),
                max(RESUME_TOKENS // 4, round(sum(row[1] for row in rows) / len(rows))))

    def summary(self, days=7, now=None):
        """Per day (newest first): requests, tokens, resumes written with GPT-OSS, fallbacks; and what is left."""
        now = time.time() if now is None else now
        since = time.strftime('%Y-%m-%d', time.localtime(now - (days - 1) * 86400))
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT day, SUM(outcome IN ('ok','probe','retry','limit')), "
                "COALESCE(SUM(CASE WHEN outcome IN ('ok','probe','retry','limit') THEN prompt_tokens END),0), "
                "COALESCE(SUM(CASE WHEN outcome IN ('ok','probe','retry','limit') THEN completion_tokens END),0), "
                "COALESCE(SUM(CASE WHEN outcome IN ('ok','probe','retry','limit') THEN total_tokens END),0), "
                "COUNT(DISTINCT CASE WHEN outcome='ok' THEN job END), SUM(outcome='fallback'), "
                "COUNT(DISTINCT CASE WHEN outcome='fallback' THEN job END), SUM(outcome='limit') "
                "FROM requests WHERE day >= ? GROUP BY day ORDER BY day DESC", (since,)).fetchall()
            last_fallback = db.execute("SELECT at, detail FROM requests WHERE outcome='fallback' ORDER BY at DESC "
                                       "LIMIT 1").fetchone()
        history = [dict(zip(('day', 'requests', 'prompt_tokens', 'completion_tokens', 'tokens', 'resumes',
                             'fallback_requests', 'fallback_resumes', 'limited'), row)) for row in rows]
        requests_left, tokens_left = self.left(now)
        blocked = self.blocked(now)
        need = self.per_resume(now=now)
        return {'today': time.strftime('%Y-%m-%d', time.localtime(now)), 'history': history,
                'left': {'requests': requests_left, 'tokens': tokens_left,
                         'resumes': max(0, min((requests_left - RESERVE_REQUESTS) // need[0],
                                               (tokens_left - RESERVE_TOKENS) // need[1]))},
                'per_resume': {'requests': need[0], 'tokens': need[1]},
                'reported': self.last_headers(now=now),
                'blocked_until': None if blocked is None else {'until': blocked[0], 'reason': blocked[1]},
                'last_fallback': None if last_fallback is None else {'at': last_fallback[0],
                                                                     'reason': last_fallback[1]}}


def free_plan(headers):
    """True: the limits Groq reported are the free plan's; False: higher (a paid plan); None: not reported."""
    requests, tokens = _int(headers.get('x-ratelimit-limit-requests')), _int(headers.get('x-ratelimit-limit-tokens'))
    if requests is None or tokens is None:
        return None
    return requests <= FREE['requests_per_day'] and tokens <= FREE['tokens_per_minute']


class GroqModel:
    """The resume_bot model interface (generate, derive, runtime) for GPT-OSS 120B on Groq, with the default model as
    the fallback (``fallback``: a function returning the default model's client)."""

    profile = None  # nothing to unload when a job ends

    def __init__(self, root, fallback, max_tokens=4096, deadline=600, num_ctx=None, timeout=TIMEOUT):
        self.model = MODEL
        self.root = Path(root)
        self.url = HOST
        self.fallback = fallback
        self.max_tokens = max_tokens
        self.deadline = deadline
        self.num_ctx = num_ctx
        self.timeout = timeout
        self.ledger = Ledger(self.root)

    def derive(self, max_tokens=None, deadline=None, num_ctx=None):
        return GroqModel(self.root, self.fallback, max_tokens or self.max_tokens, deadline or self.deadline,
                         num_ctx or self.num_ctx, self.timeout)

    def runtime(self):
        return None  # nothing runs on this laptop's GPU

    # ---- one request -------------------------------------------------------------------------------------------

    def generate(self, prompt, schema=None, on_progress=None):
        identity = privacy.current()
        state = identity.state if identity is not None else {}
        try:
            if state.get('fallback'):
                raise Fallback(state['fallback'], outcome='skipped')
            try:
                return self._generate(prompt, schema, on_progress, identity, state)
            except (KeyError, IndexError, TypeError, AttributeError, sqlite3.Error) as error:
                raise Fallback(f'GPT-OSS 120B could not be used ({type(error).__name__}).') from error
        except Fallback as reason:
            if reason.sticky:
                state['fallback'] = str(reason)
            return self._fall_back(prompt, schema, on_progress, reason, identity)

    def _fall_back(self, prompt, schema, on_progress, reason, identity):
        client = self.fallback(self.max_tokens, self.deadline, self.num_ctx)
        if reason.outcome != 'skipped':
            # 'local': a document read before its candidate is known, which never goes to Groq (not a fallback).
            try:
                self.ledger.record('local' if reason.outcome == 'local' else 'fallback',
                                   job=getattr(identity, 'job', None), detail=str(reason))
            except sqlite3.Error:
                pass  # the request still runs; the job's record says it moved
        active = active_stage()
        if active is not None:
            execution, row = active
            row['model_fallback'] = {'from': MODEL, 'to': client.model, 'reason': _scrub(reason)}
            total(row, 'fallback_requests', 1)
            execution.publish()
        from .ollama import generate
        return generate(client, prompt, schema, on_progress)

    def _generate(self, prompt, schema, on_progress, identity, state):
        key = api_key()
        if key is None:
            raise Fallback(f'No Groq API key is set ({KEY_VARIABLE}).')
        if identity is None or not identity.known:
            raise Fallback('Candidate documents are read on this laptop: GPT-OSS 120B receives only a known '
                           'candidate’s facts, with personal details withheld.', sticky=False, outcome='local')
        blocked = self.ledger.blocked()
        if blocked is not None:
            raise Fallback(f'GPT-OSS 120B reached a free daily limit: {blocked[1]}')
        if 'admitted' not in state:
            requests_left, tokens_left = self.ledger.left()
            need_requests, need_tokens = self.ledger.per_resume()
            if (requests_left - RESERVE_REQUESTS < need_requests
                    or tokens_left - RESERVE_TOKENS < need_tokens):
                raise Fallback(f'GPT-OSS 120B’s free daily limit has {requests_left} requests and about '
                               f'{tokens_left:,} tokens left, and a resume needs about {need_requests} requests and '
                               f'{need_tokens:,} tokens.', outcome='admission')
            state['admitted'] = time.time()
        self._check_plan(key)
        text, mapping = identity.redact(prompt)
        estimate = int((len(SYSTEM) + len(text) + len(json.dumps(schema) if schema else '')) / CHARS_PER_TOKEN) + 60
        room = FREE['tokens_per_minute'] - estimate - 200
        answer = min(self.max_tokens + REASONING_TOKENS, room)
        if answer < MIN_ANSWER_TOKENS:
            raise Fallback(f'This request (about {estimate:,} tokens) does not fit the free plan’s '
                           f'{FREE["tokens_per_minute"]:,} tokens a minute.', sticky=False, outcome='too_large')
        requests_left, tokens_left = self.ledger.left()
        if requests_left <= RESERVE_REQUESTS or tokens_left - RESERVE_TOKENS < estimate + answer // 2:
            raise Fallback('GPT-OSS 120B reached the free plan’s daily limit while writing this resume.')
        body = {'model': GROQ_MODEL, 'temperature': 0, 'max_completion_tokens': answer,
                'reasoning_effort': REASONING, 'include_reasoning': False,
                'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': text}],
                'response_format': ({'type': 'json_schema', 'json_schema': {'name': 'answer', 'schema': schema,
                                                                            'strict': False}}
                                    if schema is not None else {'type': 'json_object'})}
        started = time.monotonic()
        if on_progress is not None:
            on_progress({'phase': 'waiting', 'chars': 0, 'chunks': 0, 'elapsed': 0.0})
        result, usage = self._send(key, body, estimate + min(answer, 1000), identity, schema)
        content = result['choices'][0]['message'].get('content') or ''
        try:
            parsed = json.loads(content)
        except ValueError as exc:
            raise Fallback('GPT-OSS 120B did not answer with JSON.', sticky=False) from exc
        if not isinstance(parsed, dict):
            raise Fallback('GPT-OSS 120B did not answer with a JSON object.', sticky=False)
        try:
            parsed = identity.restore(parsed, mapping)
        except privacy.PrivacyError as exc:
            raise Fallback(str(exc), sticky=False) from exc
        if on_progress is not None:
            on_progress({'phase': 'done', 'chars': len(content), 'chunks': 1,
                         'fields_emitted': len(parsed), 'elapsed': time.monotonic() - started,
                         'eval_count': usage.get('completion_tokens'),
                         'prompt_eval_count': usage.get('prompt_tokens')})
        return parsed

    def _check_plan(self, key):
        """Never send candidate facts with a key whose organization is on a paid plan."""
        mark = fingerprint(key)
        plan = self.ledger.plan(mark)
        if plan is not None and not plan['free']:
            raise Fallback(f'The Groq key belongs to a paid plan ({plan["limit_requests"]:,} requests a day); '
                           'ResumeOps uses only the free plan.')
        if plan is not None and time.time() - plan['checked'] < PLAN_CHECK_SECONDS:
            return
        # A request without candidate data, to read the limits Groq reports for this key.
        body = {'model': GROQ_MODEL, 'temperature': 0, 'max_completion_tokens': 64, 'reasoning_effort': REASONING,
                'include_reasoning': False, 'messages': [{'role': 'user', 'content': 'Reply with OK.'}]}
        try:
            result, headers, seconds = self._post(key, body)
        except _Refused as refused:
            self.ledger.record('limit' if refused.code == 429 else 'error', headers=refused.headers,
                               detail=f'plan check: {refused.code} {refused.message}')
            if refused.code in (401, 403):
                raise Fallback(f'Groq refused the API key ({refused.code}).') from None
            if refused.code == 429:
                raise Fallback(f'Groq refused the plan check for its free limits ({_scrub(refused.message)}).',
                               sticky=False) from None
            raise Fallback(f'Groq could not check the key’s plan ({refused.code}).') from None
        except _Failed as failed:
            self.ledger.record('error', detail=f'plan check: {failed}')
            raise Fallback(f'Groq could not be reached ({failed}).') from None
        self.ledger.record('probe', usage=result.get('usage'), seconds=seconds, headers=headers,
                           detail='plan check')
        self._observe_plan(mark, headers)

    def _observe_plan(self, mark, headers):
        free = free_plan(headers)
        limits = (_int(headers.get('x-ratelimit-limit-requests')), _int(headers.get('x-ratelimit-limit-tokens')))
        if free is None:
            raise Fallback('Groq did not report the key’s limits, so ResumeOps cannot confirm the free plan.')
        self.ledger.save_plan(mark, free, *limits)
        if not free:
            raise Fallback(f'The Groq key belongs to a paid plan ({limits[0]:,} requests a day, {limits[1]:,} tokens '
                           'a minute); ResumeOps uses only the free plan and will not use this key again.')

    def _pace(self, estimate):
        """Wait (at most MAX_WAIT seconds) until the per-minute limits leave room for this request. The job's card
        shows the wait."""
        active = active_stage()
        try:
            return self._wait_for_room(estimate, active)
        finally:
            if active is not None and active[1].get('ai_request', {}).get('state') == 'limit':
                active[1].pop('ai_request', None)
                active[0].publish()

    def room(self, estimate, now=None):
        """Seconds to wait before a request of about ``estimate`` tokens fits the per-minute limits (0: now).

        Groq refills the minute's tokens continuously (8,000 a minute: about 133 a second) and reports in each answer
        how many are left, so the wait is only what the refill needs. Without a recent answer to go by, the tokens of
        the last minute counted here stand in. Requests: at most 10 in any minute."""
        now = time.time() if now is None else now
        wait = 0.0
        with closing(self.ledger.connect()) as db:
            recent = [row[0] for row in db.execute(
                "SELECT at FROM requests WHERE at > ? AND outcome IN ('ok','probe','retry','limit') ORDER BY at",
                (now - 60,))]
        if len(recent) >= FREE['requests_per_minute']:
            wait = recent[len(recent) - FREE['requests_per_minute']] + 60 - now + 0.2
        reported = self.ledger.last_headers(seconds=60, now=now)
        rate = FREE['tokens_per_minute'] / 60
        if reported and reported['remaining_tokens'] is not None:
            available = min(FREE['tokens_per_minute'], reported['remaining_tokens'] + (now - reported['at']) * rate)
            if available < estimate:
                wait = max(wait, (estimate - available) / rate + 0.2)
        elif self.ledger.window(60, now)[1] + estimate > FREE['tokens_per_minute']:
            wait = max(wait, 5.0)
        return max(0.0, wait)

    def _wait_for_room(self, estimate, active):
        waited = 0.0
        job = cancellation.active()
        while True:
            wait = min(self.room(estimate), 60.0)
            if wait <= 0:
                return waited
            if waited + wait > MAX_WAIT:
                raise Fallback('Groq’s per-minute free limits stayed full for three minutes.', sticky=False)
            if active is not None and 'ai_request' not in active[1]:
                execution, row = active
                row['ai_request'] = {'model': MODEL, 'server': HOST, 'started': execution.clock(), 'state': 'limit'}
                execution.publish()
            self._sleep(wait, job)
            waited += wait

    @staticmethod
    def _sleep(seconds, job):
        if job is not None:
            job.wait(seconds)
            job.check()
        else:
            time.sleep(seconds)

    def _post(self, key, body):
        """(answer, headers, seconds) of one Groq request; Fallback for an answer ResumeOps cannot use."""
        request = Request(api_url() + '/chat/completions', data=json.dumps(body).encode('utf-8'), method='POST',
                          headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                                   'User-Agent': 'ResumeOps'})
        started = time.monotonic()
        job = cancellation.active()
        cancellation.check()
        try:
            with (job.open(request, self.timeout) if job else urlopen(request, timeout=self.timeout)) as response:
                headers = {name.lower(): value for name, value in response.headers.items()}
                result = json.load(response)
        except HTTPError as error:
            cancellation.check()
            headers = {name.lower(): value for name, value in (error.headers or {}).items()}
            try:
                detail = json.loads(error.read().decode('utf-8', 'replace')).get('error') or {}
            except (OSError, ValueError, AttributeError):
                detail = {}
            message = detail.get('message') if isinstance(detail, dict) else str(detail)
            raise _Refused(error.code, str(message or error.reason or ''), headers,
                           detail.get('code') if isinstance(detail, dict) else None) from None
        except (URLError, TimeoutError, OSError, ValueError) as error:
            cancellation.check()
            raise _Failed(_scrub(getattr(error, 'reason', error))) from None
        if not isinstance(result, dict) or not result.get('choices'):
            raise _Failed('Groq returned an answer without choices.')
        return result, headers, time.monotonic() - started

    def _send(self, key, body, estimate, identity, schema):
        """Send with the per-minute limits respected; retry what can succeed when repeated."""
        job = getattr(identity, 'job', None)
        mark = fingerprint(key)
        attempts, failures = 0, 0
        while True:
            attempts += 1
            self._pace(estimate)
            active = active_stage()
            telemetry = self._telemetry_start(active)
            try:
                result, headers, seconds = self._post(key, body)
            except _Refused as refused:
                self._telemetry_end(active, telemetry, None, None, failed=True)
                self.ledger.record('limit' if refused.code == 429 else 'error', job=job, headers=refused.headers,
                                   detail=f'{refused.code} {refused.message}')
                if refused.code == 429:
                    wait = _seconds(refused.headers.get('retry-after')) or 10.0
                    daily = re.search(r'per day|\((?:RPD|TPD)\)', refused.message, re.IGNORECASE)
                    if daily or wait > 120:
                        self.ledger.block(time.time() + min(wait, 86400), refused.message)
                        raise Fallback('GPT-OSS 120B reached a free daily limit (Groq: '
                                       f'{_scrub(refused.message)})') from None
                    if attempts > 4:
                        raise Fallback('Groq kept refusing requests for its per-minute limit.', sticky=False) from None
                    self._sleep(min(wait, 60.0) + 0.5, cancellation.active())
                    continue
                if refused.code in (401, 403):
                    raise Fallback(f'Groq refused the API key ({refused.code}).') from None
                if refused.code == 413 or 'too large' in refused.message.lower():
                    raise Fallback('This request is too large for Groq’s free plan.', sticky=False) from None
                if refused.code == 400 and schema is not None and body['response_format']['type'] == 'json_schema':
                    # The answer did not match the schema, or Groq does not take this schema: once more, as JSON.
                    body = {**body, 'response_format': {'type': 'json_object'},
                            'messages': [{'role': 'system', 'content': SYSTEM + ' The JSON object must match this '
                                          'JSON schema: ' + json.dumps(schema)}, body['messages'][1]]}
                    continue
                if refused.code >= 500 and failures < 1:
                    failures += 1
                    self._sleep(3.0, cancellation.active())
                    continue
                raise Fallback(f'Groq could not answer ({refused.code}: {_scrub(refused.message)}).',
                               sticky=refused.code != 400) from None
            except _Failed as failed:
                self._telemetry_end(active, telemetry, None, None, failed=True)
                self.ledger.record('error', job=job, detail=str(failed))
                if failures < 1:
                    failures += 1
                    self._sleep(3.0, cancellation.active())
                    continue
                raise Fallback(f'Groq could not be reached ({failed}).') from None
            usage = result.get('usage') or {}
            choice = result['choices'][0]
            length = choice.get('finish_reason') == 'length'
            self.ledger.record('retry' if length else 'ok', job=job, usage=usage, seconds=seconds, headers=headers)
            self._telemetry_end(active, telemetry, result, usage)
            if result.get('model') not in (None, GROQ_MODEL):
                raise Fallback(f'Groq answered with {_scrub(result.get("model"))}, not {GROQ_MODEL}.')
            self._observe_plan(mark, headers)
            if length:
                larger = min(body['max_completion_tokens'] * 2, FREE['tokens_per_minute'] - estimate - 200)
                if larger <= body['max_completion_tokens']:
                    raise Fallback('GPT-OSS 120B’s answer did not fit the free plan’s token limit.', sticky=False)
                body = {**body, 'max_completion_tokens': larger}
                continue
            return result, usage

    # ---- what the job's record shows -----------------------------------------------------------------------------

    def _telemetry_start(self, active):
        if active is None:
            return None
        execution, row = active
        row['ai_requests'] += 1
        model = row.setdefault('models', {}).setdefault(MODEL, {'requests': 0})
        model['requests'] += 1
        model['server'] = HOST
        previous = next((event['last_model'] for event in reversed(execution.events) if event.get('last_model')),
                        None)
        if previous is not None and previous != MODEL:
            total(model, 'switches', 1)
        row['last_model'] = MODEL
        row['ai_request'] = {'model': MODEL, 'server': HOST, 'started': execution.clock(), 'state': 'cloud',
                             'checked': execution.clock()}
        execution.publish()
        return time.monotonic()

    def _telemetry_end(self, active, started, result, usage, failed=False):
        if active is None:
            return
        execution, row = active
        with execution.publish_lock:
            row.pop('ai_request', None)
            model = row['models'][MODEL]
            if failed:
                total(model, 'failed_requests', 1)
            else:
                if result.get('model') == GROQ_MODEL:
                    model['executed'] = MODEL  # Groq named the model in its answer
                    total(model, 'confirmed', 1)
                for field in ('prompt_tokens', 'completion_tokens'):
                    if isinstance(usage.get(field), int):
                        total(model, field, usage[field])
                if isinstance(usage.get('prompt_time'), (int, float)) and isinstance(usage.get('completion_time'),
                                                                                     (int, float)):
                    total(model, 'inference_seconds', usage['prompt_time'] + usage['completion_time'])
                    total(model, 'inference_samples', 1)
            total(model, 'request_seconds', time.monotonic() - started)
            execution.publish()


class _Refused(Exception):
    def __init__(self, code, message, headers, kind=None):
        super().__init__(f'{code} {message}')
        self.code, self.message, self.headers, self.kind = code, message, headers, kind


class _Failed(Exception):
    pass


def unused():
    """The usage summary before the first request."""
    return {'today': time.strftime('%Y-%m-%d'), 'history': [],
            'left': {'requests': FREE['requests_per_day'], 'tokens': FREE['tokens_per_day'],
                     'resumes': min((FREE['requests_per_day'] - RESERVE_REQUESTS) // RESUME_REQUESTS,
                                    (FREE['tokens_per_day'] - RESERVE_TOKENS) // RESUME_TOKENS)},
            'per_resume': {'requests': RESUME_REQUESTS, 'tokens': RESUME_TOKENS}, 'reported': None,
            'blocked_until': None, 'last_fallback': None}


def status(root):
    """What the model list shows: whether a key is set, the plan last confirmed, and the usage per day."""
    ledger = Ledger(root)
    key = api_key()
    try:
        # Reading the model list never creates the log: before the first request there is nothing to read.
        plan = ledger.plan(fingerprint(key)) if key and ledger.path.exists() else None
        usage = ledger.summary() if ledger.path.exists() else unused()
    except sqlite3.Error:
        plan, usage = None, None
    return {'key': key is not None, 'key_variable': KEY_VARIABLE,
            'plan': None if plan is None else {'free': bool(plan['free']), 'checked': plan['checked'],
                                               'limit_requests': plan['limit_requests'],
                                               'limit_tokens': plan['limit_tokens']},
            'limits': dict(FREE), 'usage': usage}
