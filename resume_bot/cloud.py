"""Free cloud models: the ResumeOps models that run off this laptop, on their providers' free plans only.

The list (CATALOG), each an option in the model dropdown and never the default:

* Groq's free plan: GPT-OSS 120B and Qwen 3.8 27B (a preview model), each with its own limits: 10 requests and 8,000
  tokens a minute, 100 requests and 200,000 tokens a day (console.groq.com/docs/rate-limits, 24 Dec 2026).
* Cloudflare Workers AI's free allocation: Gemma 4 26B and GLM 4.7 Flash, sharing 10,000 neurons a day (reset at
  00:00 UTC). ResumeOps stops at 9,000, so a resume never runs into the paid rate of an account on Workers Paid.
* OpenRouter's free (":free") models: GLM 5.3 and NVIDIA Nemotron 3 Ultra, 3.5 Super VL and 3.5 Lightning, sharing 20
  requests a minute and 50 a day. Their providers log or may use what is sent (NVIDIA: "to improve NVIDIA products";
  Decart: "to develop, improve ... the Platform"), so these four are for the fictional test candidates only
  (privacy.Identity.synthetic): a real candidate's job never sends them anything, and they are never a fallback.

Rules, for every cloud model:

* Nothing is ever paid. Before every request ResumeOps checks that the provider will not charge it. Groq: the limits it
  reported in the last 10 minutes are the free plan's, or else a request without candidate data reads them; a paid plan
  is never used again. OpenRouter: the account has never bought credits and has spent nothing, the model is a ":free"
  one priced at 0, and its free requests for the day are not used up; an answer that cost anything stops OpenRouter
  for good. Cloudflare: the neurons used today, with this request's, stay under 9,000.
* Keys: environment variables (on Windows also the account's user variables, so a key set after the dashboard started
  is used without a restart). They are never written to a file, a log, a job record or a page, and each is sent only to
  its own provider.
* Fallback: past a model's limits, or when its provider cannot answer, a request moves to the next free model of
  CHAIN (models for real candidates only), and past those to the default model on this laptop (qwen2.5:7b). It is never
  silent: the job's record names each move and its reason, and the usage log counts it.
* Privacy (resume_bot.privacy): only a job whose candidate is known sends anything, with the name, contact details,
  links and identity numbers replaced by placeholders and restored in the answer. Reading an uploaded resume (before
  the candidate is known) always runs on this laptop.
* Usage: .resumeops-cloud-usage.sqlite in the workspace logs each request (no prompts, no answers, no candidate data):
  the provider, model, tokens, neurons and the quota the provider reported, and the resumes each model wrote, per day.
"""
from __future__ import annotations

import calendar
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from . import cancellation, privacy
from .execution import active_stage, total

LEDGER = '.resumeops-cloud-usage.sqlite'
LEDGER_VARIABLE = 'RESUMEOPS_CLOUD_LEDGER'  # another log (quality_benchmark.py keeps its own, beside its results)
# Kept back when deciding whether a resume starts on a model, for what is never planned for: another program on the
# same key, or a count that differs a little from the provider's. A resume under way may use them: past its free
# limit a provider refuses (and the request moves on), it never charges.
RESERVE_REQUESTS = 2
RESERVE_TOKENS = 4000
# What a resume needs until this laptop has measured it on a model: 6-11 requests and about 6,500 tokens on GPT-OSS
# 120B for the 13 fictional IT applications (24 Dec 2026), with room for longer answers and reasoning.
RESUME_REQUESTS = 12
RESUME_TOKENS = 25000
MIN_ANSWER_TOKENS = 768
CHARS_PER_TOKEN = 3.2  # conservative for English and JSON
VERIFY_SECONDS = 600  # Groq: limits reported this recently confirm the free plan for the next request
CHECK_SECONDS = 60  # OpenRouter: one account check covers the requests of the next minute
PRICES_SECONDS = 6 * 3600  # OpenRouter: how long its published free prices are taken as read
MAX_WAIT = 180  # seconds one request may wait for a per-minute limit
TIMEOUT = 120
COUNTED = ('ok', 'probe', 'retry', 'limit')  # requests the provider counted against its limits
SYSTEM = ('You are the writing model of a resume tool. Answer with exactly one JSON object and nothing else. '
          'Personal details are withheld and written as placeholders such as [NAME_1], [EMAIL_1], [PHONE_1], '
          '[LINK_1], [LOCATION_1], [ID_1] or [PERSONAL_1]: copy a placeholder exactly when it is needed, never '
          'change its number, never invent one and never guess what it stands for.')


@dataclass(frozen=True)
class Spec:
    name: str  # the name in the dropdown and in job records
    provider: str
    remote: str  # the provider's own name
    label: str
    short: str
    parameters: str | None
    architecture: str
    audience: str = 'candidates'  # or 'synthetic': the fictional test candidates only
    max_output: int = 8192
    json_mode: str = 'schema'  # 'schema' (json_schema, then json_object), 'object', or 'prompt' (no response_format)
    extra: tuple = ()  # (field, value) pairs added to each request
    reasoning_tokens: int = 0  # allowed for reasoning on top of a step's answer
    # The model thinks before it answers unless told not to (chat_template_kwargs enable_thinking false; OpenRouter:
    # reasoning enabled false). Gemma 4 26B and GLM 4.7 Flash on Cloudflare spent 6,144 and 1,824 answer tokens on
    # thinking for one project description and wrote no answer; told not to, they answered in 39 and 38 tokens.
    # Nemotron 3.5 Lightning on OpenRouter thought through 8,192 tokens and wrote no answer; told not to, 63 tokens.
    no_thinking: bool = False
    effort: str | None = None  # OpenRouter: how much a model thinks that cannot answer without thinking
    neurons: tuple | None = None  # Cloudflare: neurons per million (input, output) tokens
    preview: bool = False
    license: str | None = None
    source: str = ''  # where its free availability was confirmed

    @property
    def synthetic_only(self):
        return self.audience == 'synthetic'


CATALOG = (
    Spec('groq/openai/gpt-oss-120b', 'groq', 'openai/gpt-oss-120b', 'GPT-OSS 120B (Groq free plan)',
         'GPT-OSS 120B (Groq, free)', '117B (5.1B active)', 'moe', max_output=65536,
         extra=(('reasoning_effort', 'low'), ('include_reasoning', False)), reasoning_tokens=1024,
         license='Apache-2.0', source='console.groq.com/docs/rate-limits'),
    Spec('groq/qwen/qwen3.8-27b', 'groq', 'qwen/qwen3.8-27b', 'Qwen 3.8 27B (Groq free plan, preview)',
         'Qwen 3.8 27B (Groq, free)', '27B', 'dense', max_output=16384, extra=(('reasoning_effort', 'none'),),
         preview=True, source='console.groq.com/docs/model/qwen/qwen3.8-27b'),
    Spec('cloudflare/gemma-4-26b-a4b-it', 'cloudflare', '@cf/google/gemma-4-26b-a4b-it',
         'Gemma 4 26B (Cloudflare free allocation)', 'Gemma 4 26B (Cloudflare, free)', '26B (4B active)', 'moe',
         neurons=(9091, 27273), no_thinking=True, source='developers.cloudflare.com/workers-ai/platform/pricing'),
    Spec('cloudflare/glm-4.7-flash', 'cloudflare', '@cf/zai-org/glm-4.7-flash',
         'GLM 4.7 Flash (Cloudflare free allocation)', 'GLM 4.7 Flash (Cloudflare, free)', None, 'moe',
         no_thinking=True, neurons=(5500, 36400), source='developers.cloudflare.com/workers-ai/platform/pricing'),
    Spec('openrouter/z-ai/glm-5.3:free', 'openrouter', 'z-ai/glm-5.3:free',
         'GLM 5.3 (OpenRouter free, fictional tests only)', 'GLM 5.3 (OpenRouter, tests)', None, 'moe',
         audience='synthetic', reasoning_tokens=4096, effort='low', source='openrouter.ai/z-ai/glm-5.3:free'),
    Spec('openrouter/nvidia/nemotron-3-ultra-550b-a55b:free', 'openrouter', 'nvidia/nemotron-3-ultra-550b-a55b:free',
         'Nemotron 3 Ultra 550B (OpenRouter free, fictional tests only)', 'Nemotron 3 Ultra (OpenRouter, tests)',
         '550B (55B active)', 'moe', audience='synthetic', json_mode='prompt', no_thinking=True,
         source='openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free'),
    Spec('openrouter/nvidia/nemotron-3.5-super-vl:free', 'openrouter', 'nvidia/nemotron-3.5-super-vl:free',
         'Nemotron 3.5 Super VL (OpenRouter free, fictional tests only)', 'Nemotron 3.5 Super VL (OpenRouter, tests)',
         '120B (12B active)', 'moe', audience='synthetic', no_thinking=True,
         source='openrouter.ai/nvidia/nemotron-3.5-super-vl:free'),
    Spec('openrouter/nvidia/nemotron-3.5-lightning:free', 'openrouter', 'nvidia/nemotron-3.5-lightning:free',
         'Nemotron 3.5 Lightning (OpenRouter free, fictional tests only)', 'Nemotron 3.5 Lightning (OpenRouter, tests)',
         '30B (3B active)', 'moe', audience='synthetic', json_mode='prompt', no_thinking=True,
         source='openrouter.ai/nvidia/nemotron-3.5-lightning:free'),
)
SPECS = {spec.name: spec for spec in CATALOG}
# Where a real candidate's request goes when the model before it cannot take it: free models whose providers keep and
# train on nothing, then the default model on this laptop. The OpenRouter models are never in it.
CHAIN = ('groq/openai/gpt-oss-120b', 'groq/qwen/qwen3.8-27b', 'cloudflare/gemma-4-26b-a4b-it',
         'cloudflare/glm-4.7-flash')


class Fallback(Exception):
    """This request runs on the next model instead. ``sticky``: so does the rest of the job. ``outcome``: 'local' goes
    straight to this laptop; 'unconfigured', 'privacy' and 'skipped' are not logged as requests."""

    def __init__(self, reason, sticky=True, outcome='fallback'):
        super().__init__(reason)
        self.sticky = sticky
        self.outcome = outcome


def is_cloud(name):
    return name in SPECS


def chain(name):
    """The models a request on ``name`` may move to, in order (the default model on this laptop comes after)."""
    return tuple(model for model in CHAIN if model != name)


def fingerprint(provider, value):
    """Which key (or account) a check belongs to, without the key: a different key is checked again."""
    return hashlib.sha256(f'resumeops-{provider}\0{value}'.encode()).hexdigest()[:16]


def _variable(name, test_variable):
    value = (os.environ.get(name) or '').strip()
    if not value and os.name == 'nt' and not os.environ.get(test_variable):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as handle:
                value = str(winreg.QueryValueEx(handle, name)[0] or '').strip()
        except OSError:
            value = ''
    return value


def _seconds(value):
    """Durations as providers report them: "2m59.56s", "7.66s", "120ms", "14m24s" or plain seconds."""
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


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _utc_day(at):
    return time.strftime('%Y-%m-%d', time.gmtime(at))


def _next_utc_midnight(now):
    day = time.gmtime(now)
    return calendar.timegm((day.tm_year, day.tm_mon, day.tm_mday, 0, 0, 0)) + 86400


def _scrub_patterns(text):
    text = re.sub(r'gsk_[A-Za-z0-9]+', 'gsk_…', str(text))
    text = re.sub(r'sk-or-[A-Za-z0-9-]+', 'sk-or-…', text)
    return re.sub(r'org_[A-Za-z0-9]+', 'org_…', text)


def json_object(content):
    """The JSON object in a model's answer: plain, in a ```json fence, or after a <think> block. None if there is none."""
    text = re.sub(r'(?s)<think>.*?</think>', '', content or '').strip()
    fenced = re.fullmatch(r'(?s)```(?:json)?\s*(.*?)\s*```', text)
    if fenced:
        text = fenced.group(1)
    for candidate in (text, text[text.find('{'):text.rfind('}') + 1] if '{' in text else ''):
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
        except ValueError:
            continue
        return parsed if isinstance(parsed, dict) else None
    return None


# ---- the usage log -----------------------------------------------------------------------------------------------

class Ledger:
    """The cloud usage log of one workspace, shared by the dashboard and the watcher (SQLite, one row a request).
    ``pool``: the quota a request counts against (a Groq model of one key, an OpenRouter account, a Cloudflare
    account)."""

    def __init__(self, root):
        self.path = Path(os.environ.get(LEDGER_VARIABLE) or Path(root) / LEDGER)
        self.lock = threading.Lock()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE IF NOT EXISTS requests(at REAL NOT NULL, day TEXT NOT NULL, provider TEXT NOT NULL, '
                   'pool TEXT NOT NULL, model TEXT NOT NULL, job TEXT, outcome TEXT NOT NULL, prompt_tokens INTEGER, '
                   'completion_tokens INTEGER, total_tokens INTEGER, neurons REAL, seconds REAL, '
                   'limit_requests INTEGER, remaining_requests INTEGER, limit_tokens INTEGER, remaining_tokens INTEGER, '
                   'reset_tokens REAL, reset_requests REAL, detail TEXT)')
        db.execute('CREATE INDEX IF NOT EXISTS requests_pool_at ON requests(pool, at)')
        db.execute('CREATE INDEX IF NOT EXISTS requests_model_day ON requests(model, day)')
        db.execute('CREATE TABLE IF NOT EXISTS plan(provider TEXT NOT NULL, key TEXT NOT NULL, checked REAL NOT NULL, '
                   'free INTEGER NOT NULL, detail TEXT, PRIMARY KEY(provider, key))')
        db.execute('CREATE TABLE IF NOT EXISTS blocked(pool TEXT NOT NULL, until REAL NOT NULL, reason TEXT)')
        return db

    def record(self, spec, pool, outcome, job=None, usage=None, seconds=None, reported=None, neurons=None,
               detail=None, at=None):
        at = time.time() if at is None else at
        usage = usage or {}
        reported = reported or {}
        with self.lock, closing(self.connect()) as db, db:
            db.execute('INSERT INTO requests VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (
                at, time.strftime('%Y-%m-%d', time.localtime(at)), spec.provider, pool, spec.name, job, outcome,
                _int(usage.get('prompt_tokens')), _int(usage.get('completion_tokens')), _int(usage.get('total_tokens')),
                None if neurons is None else round(neurons, 3), None if seconds is None else round(seconds, 3),
                reported.get('limit_requests'), reported.get('remaining_requests'), reported.get('limit_tokens'),
                reported.get('remaining_tokens'), reported.get('reset_tokens'), reported.get('reset_requests'),
                None if detail is None else _scrub_patterns(detail)[:300]))

    def block(self, pool, until, reason):
        with self.lock, closing(self.connect()) as db, db:
            db.execute('INSERT INTO blocked VALUES (?,?,?)', (pool, until, _scrub_patterns(reason)[:300]))

    def blocked(self, pool, now=None):
        now = time.time() if now is None else now
        with closing(self.connect()) as db:
            return db.execute('SELECT until, reason FROM blocked WHERE pool=? AND until > ? ORDER BY until DESC '
                              'LIMIT 1', (pool, now)).fetchone()

    def plan(self, provider, key):
        with closing(self.connect()) as db:
            row = db.execute('SELECT checked, free, detail FROM plan WHERE provider=? AND key=?',
                             (provider, key)).fetchone()
        if row is None:
            return None
        return {'checked': row[0], 'free': bool(row[1]), **(json.loads(row[2]) if row[2] else {})}

    def save_plan(self, provider, key, free, **detail):
        with self.lock, closing(self.connect()) as db, db:
            db.execute('INSERT OR REPLACE INTO plan VALUES (?,?,?,?,?)',
                       (provider, key, time.time(), int(bool(free)), json.dumps(detail)))

    def times(self, pool, seconds, now=None):
        """When the counted requests of the last ``seconds`` were sent, oldest first."""
        now = time.time() if now is None else now
        with closing(self.connect()) as db:
            return [row[0] for row in db.execute(
                f"SELECT at FROM requests WHERE pool=? AND at > ? AND outcome IN {COUNTED} ORDER BY at",
                (pool, now - seconds))]

    def window(self, pool, seconds, now=None):
        """(counted requests, their tokens, their neurons) in the last ``seconds``."""
        now = time.time() if now is None else now
        with closing(self.connect()) as db:
            requests, tokens, neurons = db.execute(
                f"SELECT COUNT(*), COALESCE(SUM(total_tokens),0), COALESCE(SUM(neurons),0) FROM requests WHERE "
                f"pool=? AND at > ? AND outcome IN {COUNTED}", (pool, now - seconds)).fetchone()
        return requests, tokens, neurons

    def since(self, pool, at, row=None):
        """(counted requests, their neurons) after ``at``. With ``row`` (a report's own row): also those saved after
        it at the same time, since Windows' clock can give two rows one time (a request sent just after OpenRouter's
        key check was once not counted, which left one request too many)."""
        with closing(self.connect()) as db:
            return db.execute(f"SELECT COUNT(*), COALESCE(SUM(neurons),0) FROM requests WHERE pool=? AND (at > ? OR "
                              f"(at = ? AND rowid > ?)) AND outcome IN {COUNTED}",
                              (pool, at, at, 1 << 62 if row is None else row)).fetchone()

    def reported(self, pool, seconds=86400, now=None):
        """The quota the provider last reported for ``pool`` (Groq: in each answer; OpenRouter: by its key check), with
        its ``row`` for ``since``."""
        now = time.time() if now is None else now
        with closing(self.connect()) as db:
            row = db.execute('SELECT at, limit_requests, remaining_requests, limit_tokens, remaining_tokens, '
                             'reset_tokens, reset_requests, rowid FROM requests WHERE pool=? AND remaining_requests IS '
                             'NOT NULL AND at > ? ORDER BY at DESC, rowid DESC LIMIT 1',
                             (pool, now - seconds)).fetchone()
        return None if row is None else dict(zip(('at', 'limit_requests', 'remaining_requests', 'limit_tokens',
                                                  'remaining_tokens', 'reset_tokens', 'reset_requests', 'row'), row))

    def began(self, pool, model, job, days=7, now=None):
        """How ``job`` went on ``model`` so far: True when it ran there, the reason when it moved off before it ran,
        None when it has not reached it."""
        since = (time.time() if now is None else now) - days * 86400
        with closing(self.connect()) as db:
            ran = db.execute("SELECT COUNT(*) FROM requests WHERE pool=? AND model=? AND job=? AND at > ? AND outcome "
                             "IN ('ok', 'retry')", (pool, model, job, since)).fetchone()[0]
            if ran:
                return True
            moved = db.execute("SELECT detail FROM requests WHERE pool=? AND model=? AND job=? AND at > ? AND "
                               "outcome='fallback' ORDER BY at LIMIT 1", (pool, model, job, since)).fetchone()
        return None if moved is None else (moved[0] or 'it moved on')

    def per_resume(self, model, days=7, now=None):
        """(requests, tokens, neurons) a resume needed on ``model`` lately: the most any job that ran on it needed
        (its answers, the answers cut short and sent again, the plan checks it caused, and each request it moved on),
        or None before there is one. The most, not the average: a resume admitted on the average ran out before its
        end whenever it was larger than most (Qwen 3.8 27B's DevOps resume needs 10 requests and a plan check, the
        average was 8). A job that moved part-way counts too: what it used plus the request that moved is never more
        than it needed, and the one that ran out is often the largest."""
        now = time.time() if now is None else now
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT COUNT(*), COALESCE(SUM(total_tokens),0), COALESCE(SUM(neurons),0) FROM requests WHERE "
                "model=? AND at > ? AND job IS NOT NULL AND outcome IN ('ok', 'retry', 'probe', 'fallback') "
                "GROUP BY job HAVING SUM(outcome='ok') >= 5", (model, now - days * 86400)).fetchall()
        if not rows:
            return None
        return tuple(max(row[index] for row in rows) for index in range(3))

    def history(self, model, days=7, now=None):
        """Per day, newest first: requests, tokens, neurons, resumes written, requests and resumes moved on."""
        now = time.time() if now is None else now
        since = time.strftime('%Y-%m-%d', time.localtime(now - (days - 1) * 86400))
        counted = f"outcome IN {COUNTED}"
        with closing(self.connect()) as db:
            rows = db.execute(
                f"SELECT day, SUM({counted}), COALESCE(SUM(CASE WHEN {counted} THEN prompt_tokens END),0), "
                f"COALESCE(SUM(CASE WHEN {counted} THEN completion_tokens END),0), "
                f"COALESCE(SUM(CASE WHEN {counted} THEN total_tokens END),0), "
                f"COALESCE(SUM(CASE WHEN {counted} THEN neurons END),0), "
                "COUNT(DISTINCT CASE WHEN outcome='ok' THEN job END), SUM(outcome='fallback'), "
                "COUNT(DISTINCT CASE WHEN outcome='fallback' THEN job END), SUM(outcome='limit') "
                "FROM requests WHERE model=? AND day >= ? GROUP BY day ORDER BY day DESC", (model, since)).fetchall()
            last = db.execute("SELECT at, detail FROM requests WHERE model=? AND outcome='fallback' ORDER BY at DESC "
                              "LIMIT 1", (model,)).fetchone()
        days_seen = [dict(zip(('day', 'requests', 'prompt_tokens', 'completion_tokens', 'tokens', 'neurons', 'resumes',
                               'fallback_requests', 'fallback_resumes', 'limited'), row)) for row in rows]
        for day in days_seen:
            day['neurons'] = round(day['neurons'], 1)
        return days_seen, None if last is None else {'at': last[0], 'reason': last[1]}


# ---- providers ---------------------------------------------------------------------------------------------------

class Provider:
    """One provider's free plan: its address, keys, quota, and the check that nothing it answers is charged."""

    name = label = host = api = test_variable = ''
    variables = ()  # environment variables, the secret first
    limits = {}
    answer_field = 'max_tokens'

    def base(self, credentials):
        return self.api

    def url(self, credentials):
        """The provider's API, or (tests only) a server on this computer. Anything else would receive the key."""
        real = self.base(credentials)
        configured = (os.environ.get(self.test_variable) or '').rstrip('/')
        if not configured or configured == real:
            return real
        parts = urlsplit(configured)
        if parts.scheme == 'http' and parts.hostname in ('127.0.0.1', 'localhost', '::1'):
            return configured
        raise ValueError(f'{self.test_variable} may only name a test server on this computer.')

    def credentials(self):
        """{variable: value}, or None while one is missing (a test server gets only the process's own variables)."""
        values = {name: _variable(name, self.test_variable) for name in self.variables}
        return values if all(values.values()) and self.valid(values) else None

    def valid(self, credentials):
        return True

    def secret(self, credentials):
        return credentials[self.variables[0]]

    def headers(self, credentials):
        return {'Authorization': 'Bearer ' + self.secret(credentials), 'Content-Type': 'application/json',
                'User-Agent': 'ResumeOps'}

    def scrub(self, text, credentials=None):
        text = _scrub_patterns(text)
        for value in (credentials or {}).values():
            if value:
                text = text.replace(value, '…')
        return text[:300]

    def pool(self, spec, credentials):
        raise NotImplementedError

    def parse(self, headers):
        """The quota an answer's headers report: {limit_requests, remaining_requests, ...} (empty when none)."""
        return {}

    def left(self, ledger, spec, pool, now=None):
        """{'requests', 'tokens', 'neurons'} left today (None: not limited that way)."""
        raise NotImplementedError

    def need(self, ledger, spec):
        measured = ledger.per_resume(spec.name)
        if measured is None:
            requests, tokens = RESUME_REQUESTS, RESUME_TOKENS
            neurons = self.neurons(spec, {'prompt_tokens': tokens * 0.6, 'completion_tokens': tokens * 0.4})
        else:
            requests = max(RESUME_REQUESTS // 2, round(measured[0]))
            tokens = max(RESUME_TOKENS // 4, round(measured[1]))
            neurons = max(measured[2], self.neurons(spec, {'prompt_tokens': 2500, 'completion_tokens': 1500}) or 0)
        return {'requests': requests, 'tokens': tokens, 'neurons': None if spec.neurons is None else round(neurons, 1)}

    def resumes(self, left, need):
        """How many more resumes today's quota can finish."""
        counts = []
        if left.get('requests') is not None:
            counts.append((left['requests'] - RESERVE_REQUESTS) // need['requests'])
        if left.get('tokens') is not None:
            counts.append((left['tokens'] - RESERVE_TOKENS) // need['tokens'])
        if left.get('neurons') is not None and need.get('neurons'):
            counts.append(int(left['neurons'] // need['neurons']))
        return max(0, min(counts)) if counts else 0

    def neurons(self, spec, usage):
        if spec.neurons is None:
            return None
        prompt, completion = (_number(usage.get(field)) or 0 for field in ('prompt_tokens', 'completion_tokens'))
        return prompt * spec.neurons[0] / 1e6 + completion * spec.neurons[1] / 1e6

    def check(self, client, spec, credentials, pool):
        """Before every request: raise Fallback unless the provider's free plan covers it."""

    def affordable(self, ledger, spec, pool, estimate, answer):
        """During a job: raise Fallback when this request would go past the day's free quota."""
        left = self.left(ledger, spec, pool)
        if left.get('requests') is not None and left['requests'] < 1:
            raise Fallback(f'{spec.short} reached its free daily requests while writing this resume.')
        if left.get('tokens') is not None and left['tokens'] - RESERVE_TOKENS < estimate + answer // 2:
            raise Fallback(f'{spec.short} reached its free daily tokens while writing this resume.')

    def observe(self, client, spec, credentials, pool, reported, result):
        """After every answer: raise Fallback when it shows the free plan no longer applies."""

    def wait(self, ledger, spec, pool, estimate, now=None):
        """Seconds before a request of about ``estimate`` tokens fits the per-minute limits (0: now)."""
        now = time.time() if now is None else now
        per_minute = self.limits.get('requests_per_minute')
        recent = ledger.times(pool, 60, now) if per_minute else []
        if per_minute and len(recent) >= per_minute:
            return max(0.0, recent[len(recent) - per_minute] + 60 - now + 0.2)
        return 0.0

    def room(self, spec, estimate):
        """The largest answer the per-minute token limit leaves for a prompt of ``estimate`` tokens."""
        per_minute = self.limits.get('tokens_per_minute')
        return spec.max_output if per_minute is None else per_minute - estimate - 200

    def daily(self, refused):
        """True when a 429 means the day's quota (not the minute's) is used up."""
        return bool(re.search(r'per[ -]day|daily|\((?:RPD|TPD)\)', refused.message, re.IGNORECASE))

    def until(self, refused, now):
        wait = _seconds(refused.headers.get('retry-after'))
        return now + min(wait, 86400) if wait else _next_utc_midnight(now)

    def body(self, spec, system, text, schema, answer):
        body = {'model': spec.remote, 'temperature': 0, self.answer_field: answer,
                'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': text}],
                **dict(spec.extra)}
        if spec.no_thinking:
            body['chat_template_kwargs'] = {'enable_thinking': False}
        if spec.json_mode == 'schema' and schema is not None:
            body['response_format'] = {'type': 'json_schema',
                                       'json_schema': {'name': 'answer', 'schema': schema, 'strict': False}}
        elif spec.json_mode in ('schema', 'object'):
            body['response_format'] = {'type': 'json_object'}
        return body

    def answered_by(self, spec, result):
        """True when the answer names this model; False when it names another; None when it names none."""
        named = result.get('model')
        if not isinstance(named, str) or not named:
            return None
        base = spec.remote.removesuffix(':free')
        return named == spec.remote or named == base or named.startswith(base + '-') or named.startswith(base + ':')

    def status(self, ledger, credentials):
        """What the model list shows of this provider: whether its keys are set and its free plan confirmed."""
        return {'configured': credentials is not None, 'variables': list(self.variables), 'plan': None}


class Groq(Provider):
    name, label, host = 'groq', 'Groq', 'api.groq.com'
    api = 'https://api.groq.com/openai/v1'
    test_variable = 'RESUMEOPS_GROQ_URL'
    variables = ('GROQ_API_KEY',)
    answer_field = 'max_completion_tokens'
    # Each model's Free plan. The Developer (paid) plan reports 1,000 requests a minute, 500,000 a day and 250,000
    # tokens a minute.
    limits = {'requests_per_minute': 10, 'requests_per_day': 100, 'tokens_per_minute': 8000, 'tokens_per_day': 200000}

    def pool(self, spec, credentials):
        return f'groq:{fingerprint("groq", self.secret(credentials))}:{spec.remote}'

    def parse(self, headers):
        return {'limit_requests': _int(headers.get('x-ratelimit-limit-requests')),
                'remaining_requests': _int(headers.get('x-ratelimit-remaining-requests')),
                'limit_tokens': _int(headers.get('x-ratelimit-limit-tokens')),
                'remaining_tokens': _int(headers.get('x-ratelimit-remaining-tokens')),
                'reset_tokens': _seconds(headers.get('x-ratelimit-reset-tokens')),
                'reset_requests': _seconds(headers.get('x-ratelimit-reset-requests'))}

    def free(self, reported):
        """True: the free plan's limits; False: higher (a paid plan); None: not reported."""
        if not reported or reported.get('limit_requests') is None or reported.get('limit_tokens') is None:
            return None
        return (reported['limit_requests'] <= self.limits['requests_per_day']
                and reported['limit_tokens'] <= self.limits['tokens_per_minute'])

    def left(self, ledger, spec, pool, now=None):
        """Requests: what Groq last reported, plus what its daily limit has refilled since, less what was sent since
        (or the local count of the last 24 hours); tokens: the local count of the last 24 hours (Groq reports no daily
        token figure).

        Groq refills the day's requests one at a time, one every 86,400 / limit seconds (864 on the free plan: its
        reset-requests header is always (limit - remaining) x 864). Without the refill, a count reported before a quiet
        spell would stay low for a whole day: too low for a resume, no request would be sent, and so no newer count
        would ever arrive."""
        now = time.time() if now is None else now
        requests, tokens, _ = ledger.window(pool, 86400, now)
        requests_left = self.limits['requests_per_day'] - requests
        reported = ledger.reported(pool, now=now)
        if reported is not None:
            limit = min(reported['limit_requests'] or self.limits['requests_per_day'],
                        self.limits['requests_per_day'])
            refilled = int(max(0.0, now - reported['at']) // (86400 / limit))
            requests_left = (min(limit, reported['remaining_requests'] + refilled)
                             - ledger.since(pool, reported['at'], reported['row'])[0])
        return {'requests': max(0, requests_left), 'tokens': max(0, self.limits['tokens_per_day'] - tokens),
                'neurons': None}

    def check(self, client, spec, credentials, pool):
        """The limits Groq reported for this key and model in the last 10 minutes are the free plan's; without such
        an answer, one request without candidate data reads them."""
        mark = fingerprint('groq', self.secret(credentials))
        plan = client.ledger.plan('groq', mark)
        if plan is not None and not plan['free']:
            raise Fallback(f'The Groq key belongs to a paid plan ({plan.get("limit_requests") or 0:,} requests a day); '
                           'ResumeOps uses only the free plan.')
        if self.free(client.ledger.reported(pool, seconds=VERIFY_SECONDS)):
            return
        body = {'model': spec.remote, 'temperature': 0, self.answer_field: 64, **dict(spec.extra),
                'messages': [{'role': 'user', 'content': 'Reply with OK.'}]}
        try:
            result, headers, seconds = client._post(credentials, body)
        except _Refused as refused:
            client.ledger.record(spec, pool, 'limit' if refused.code == 429 else 'error',
                                 reported=self.parse(refused.headers),
                                 detail=f'plan check: {refused.code} {self.scrub(refused.message, credentials)}')
            if refused.code in (401, 403):
                raise Fallback(f'Groq refused the API key ({refused.code}).') from None
            if refused.code == 429:
                if self.daily(refused):
                    client.ledger.block(pool, self.until(refused, time.time()), refused.message)
                    raise Fallback(f'{spec.short} reached a free daily limit (Groq: {refused.message})') from None
                raise Fallback(f'Groq refused the plan check for its free limits ({refused.message}).',
                               sticky=False) from None
            raise Fallback(f'Groq could not check the key’s plan ({refused.code}).') from None
        except _Failed as failed:
            client.ledger.record(spec, pool, 'error', detail=f'plan check: {failed}')
            raise Fallback(f'Groq could not be reached ({failed}).') from None
        reported = self.parse(headers)
        # Recorded with the job that needed it: a plan check uses one of the day's requests, and so is part of what
        # a resume needs (Ledger.per_resume).
        client.ledger.record(spec, pool, 'probe', job=getattr(privacy.current(), 'job', None),
                             usage=result.get('usage'), seconds=seconds, reported=reported, detail='plan check')
        self.observe(client, spec, credentials, pool, reported, result)

    def observe(self, client, spec, credentials, pool, reported, result):
        free = self.free(reported)
        if free is None:
            raise Fallback('Groq did not report the key’s limits, so ResumeOps cannot confirm the free plan.')
        client.ledger.save_plan('groq', fingerprint('groq', self.secret(credentials)), free,
                                limit_requests=reported['limit_requests'], limit_tokens=reported['limit_tokens'])
        if not free:
            raise Fallback(f'The Groq key belongs to a paid plan ({reported["limit_requests"]:,} requests a day, '
                           f'{reported["limit_tokens"]:,} tokens a minute); ResumeOps uses only the free plan and will '
                           'not use this key again.')
        if self.answered_by(spec, result) is False:
            raise Fallback(f'Groq answered with {self.scrub(result.get("model"))}, not {spec.remote}.')

    def wait(self, ledger, spec, pool, estimate, now=None):
        """Groq refills the minute's tokens continuously (8,000 a minute: about 133 a second) and reports in each
        answer how many are left, so the wait is only what the refill needs."""
        now = time.time() if now is None else now
        wait = super().wait(ledger, spec, pool, estimate, now)
        per_minute = self.limits['tokens_per_minute']
        rate = per_minute / 60
        reported = ledger.reported(pool, seconds=60, now=now)
        if reported and reported['remaining_tokens'] is not None:
            available = min(per_minute, reported['remaining_tokens'] + (now - reported['at']) * rate)
            if available < estimate:
                wait = max(wait, (estimate - available) / rate + 0.2)
        elif ledger.window(pool, 60, now)[1] + estimate > per_minute:
            wait = max(wait, 5.0)
        return max(0.0, wait)

    def until(self, refused, now):
        wait = _seconds(refused.headers.get('retry-after')) or 3600
        return now + min(wait, 86400)

    def daily(self, refused):
        wait = _seconds(refused.headers.get('retry-after')) or 0
        return super().daily(refused) or wait > 120

    def status(self, ledger, credentials):
        status = super().status(ledger, credentials)
        if credentials is not None and ledger.path.exists():
            status['plan'] = ledger.plan('groq', fingerprint('groq', self.secret(credentials)))
        return status


class OpenRouter(Provider):
    name, label, host = 'openrouter', 'OpenRouter', 'openrouter.ai'
    api = 'https://openrouter.ai/api/v1'
    test_variable = 'RESUMEOPS_OPENROUTER_URL'
    variables = ('OPENROUTER_API_KEY',)
    # Free models, for an account that has bought fewer than 10 credits (openrouter.ai/docs/api-reference/limits).
    # Shared by every free model of the account.
    limits = {'requests_per_minute': 20, 'requests_per_day': 50}

    def __init__(self):
        self._checked = {}  # pool -> (time, account facts) of the last check, for CHECK_SECONDS
        self._prices = {}  # (prices, time) of OpenRouter's model list

    def headers(self, credentials):
        return {**super().headers(credentials), 'X-Title': 'ResumeOps'}

    def pool(self, spec, credentials):
        return f'openrouter:{fingerprint("openrouter", self.secret(credentials))}'

    def left(self, ledger, spec, pool, now=None):
        """Requests: what OpenRouter last reported for the account's free models today, less what was sent since (or
        the local count since 00:00 UTC). No token limit."""
        now = time.time() if now is None else now
        reported = ledger.reported(pool, now=now)
        if reported is not None and _utc_day(reported['at']) == _utc_day(now):
            left = reported['remaining_requests'] - ledger.since(pool, reported['at'], reported['row'])[0]
        else:
            midnight = _next_utc_midnight(now) - 86400
            left = self.limits['requests_per_day'] - ledger.since(pool, midnight)[0]
        return {'requests': max(0, min(left, self.limits['requests_per_day'])), 'tokens': None, 'neurons': None}

    def check(self, client, spec, credentials, pool):
        """The model is a ":free" one priced at 0; the account has never bought credits and has spent nothing (so a
        request can never be charged); and its free requests for today are not used up."""
        if not spec.remote.endswith(':free'):
            raise Fallback('ResumeOps uses only OpenRouter’s free (":free") models.')
        mark = fingerprint('openrouter', self.secret(credentials))
        plan = client.ledger.plan('openrouter', mark)
        if plan is not None and not plan['free']:
            raise Fallback(f'This OpenRouter account {plan.get("reason") or "is not on the free tier"}; ResumeOps '
                           'will not use it again.')
        now = time.time()
        checked = self._checked.get(pool)
        if checked is None or now - checked[0] > CHECK_SECONDS:
            data = client._get(credentials, '/key')
            if not isinstance(data, dict) or not isinstance(data.get('data'), dict):
                raise Fallback('OpenRouter did not describe the key, so ResumeOps cannot confirm the free tier.')
            data = data['data']
            usage = _number(data.get('usage'))
            reason = None
            if data.get('is_free_tier') is not True:
                reason = 'has bought credits, so a request could be charged'
            elif usage is None or usage > 0:
                reason = 'has spent credits'
            if reason is not None:
                client.ledger.save_plan('openrouter', mark, False, reason=reason)
                raise Fallback(f'This OpenRouter account {reason}; ResumeOps uses only accounts on the free tier '
                               'and will not use this one again.')
            client.ledger.save_plan('openrouter', mark, True)
            daily = data.get('free_model_daily_requests') if isinstance(data.get('free_model_daily_requests'),
                                                                        dict) else {}
            reported = {'limit_requests': _int(daily.get('limit')), 'remaining_requests': _int(daily.get('remaining'))}
            if reported['remaining_requests'] is not None:
                client.ledger.record(spec, pool, 'check', reported=reported, detail='key check')
            self._checked[pool] = (now, reported)
            if reported['remaining_requests'] is not None and reported['remaining_requests'] < 1:
                client.ledger.block(pool, _next_utc_midnight(now), 'OpenRouter’s 50 free requests a day are used')
                raise Fallback('OpenRouter’s free requests for today are used up.')
        prices = self.prices(client, credentials)
        price = prices.get(spec.remote)
        if price is None:
            raise Fallback(f'OpenRouter no longer lists {spec.remote}.')
        if any(_number(value) not in (0.0, None) for value in price.values()):
            raise Fallback(f'OpenRouter lists a price for {spec.remote}: it is not free now.')

    def prices(self, client, credentials):
        """{model: its pricing} from OpenRouter's model list, read again every few hours."""
        prices, at = self._prices.get('list', ({}, 0))
        if time.time() - at < PRICES_SECONDS and prices:
            return prices
        data = client._get(credentials, '/models')
        listed = data.get('data') if isinstance(data, dict) else None
        if not isinstance(listed, list):
            raise Fallback('OpenRouter did not list its models, so ResumeOps cannot confirm the price.')
        prices = {item['id']: item.get('pricing') or {} for item in listed
                  if isinstance(item, dict) and isinstance(item.get('id'), str)}
        self._prices['list'] = (prices, time.time())
        return prices

    def observe(self, client, spec, credentials, pool, reported, result):
        cost = _number((result.get('usage') or {}).get('cost'))
        if cost:
            client.ledger.save_plan('openrouter', fingerprint('openrouter', self.secret(credentials)), False,
                                    reason=f'was charged {cost} for a request')
            raise Fallback(f'OpenRouter charged {cost} credits for a {spec.remote} answer; ResumeOps will not use '
                           'OpenRouter again.')
        if self.answered_by(spec, result) is False:
            raise Fallback(f'OpenRouter answered with {self.scrub(result.get("model"))}, not {spec.remote}.')

    def until(self, refused, now):
        reset = _number(refused.headers.get('x-ratelimit-reset'))
        if reset and reset > now * 100:  # milliseconds since the epoch
            return min(reset / 1000, now + 86400)
        return _next_utc_midnight(now)

    def body(self, spec, system, text, schema, answer):
        body = super().body(spec, system, text, schema, answer)
        body.pop('chat_template_kwargs', None)  # OpenRouter has its own setting, the same for every host
        thinking = {'enabled': False} if spec.no_thinking else {'effort': spec.effort} if spec.effort else {}
        # The answer's cost (it must be 0), and reasoning kept out of the answer.
        return {**body, 'usage': {'include': True}, 'reasoning': {**thinking, 'exclude': True}}

    def status(self, ledger, credentials):
        status = super().status(ledger, credentials)
        if credentials is not None and ledger.path.exists():
            status['plan'] = ledger.plan('openrouter', fingerprint('openrouter', self.secret(credentials)))
        return status


class Cloudflare(Provider):
    name, label, host = 'cloudflare', 'Cloudflare Workers AI', 'api.cloudflare.com'
    api = 'https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1'
    test_variable = 'RESUMEOPS_CLOUDFLARE_URL'
    variables = ('CLOUDFLARE_WORKERS_AI_TOKEN', 'CLOUDFLARE_ACCOUNT_ID')
    # The free allocation (developers.cloudflare.com/workers-ai/platform/pricing), shared by every Workers AI model
    # of the account and reset at 00:00 UTC; ResumeOps stops at CAP. Past 10,000 an account on Workers Free gets
    # errors, and one on Workers Paid is billed: neither happens to ResumeOps's requests.
    limits = {'requests_per_minute': 300, 'neurons_per_day': 10000}
    CAP = 9000

    def valid(self, credentials):
        return re.fullmatch(r'[0-9a-f]{32}', credentials['CLOUDFLARE_ACCOUNT_ID']) is not None

    def base(self, credentials):
        return self.api.format(account=quote(credentials['CLOUDFLARE_ACCOUNT_ID'], safe=''))

    def pool(self, spec, credentials):
        return f'cloudflare:{fingerprint("cloudflare", credentials["CLOUDFLARE_ACCOUNT_ID"])}'

    def left(self, ledger, spec, pool, now=None):
        now = time.time() if now is None else now
        used = ledger.since(pool, _next_utc_midnight(now) - 86400)[1]
        return {'requests': None, 'tokens': None, 'neurons': max(0.0, round(self.CAP - used, 1))}

    def check(self, client, spec, credentials, pool):
        """The neurons used today (counted here from each answer's tokens and Cloudflare's published rates) leave
        room under the cap."""
        left = self.left(client.ledger, spec, pool)['neurons']
        if left <= 0:
            client.ledger.block(pool, _next_utc_midnight(time.time()), 'the day’s free neurons are used')
            raise Fallback('Cloudflare’s free neurons for today are used up.')

    def affordable(self, ledger, spec, pool, estimate, answer):
        left = self.left(ledger, spec, pool)['neurons']
        need = self.neurons(spec, {'prompt_tokens': estimate, 'completion_tokens': answer})
        if need > left:
            raise Fallback(f'{spec.short}: this request (up to {need:,.0f} neurons) would pass the free '
                           f'{self.CAP:,} a day ({left:,.0f} left).')

    def observe(self, client, spec, credentials, pool, reported, result):
        if self.answered_by(spec, result) is False:
            raise Fallback(f'Cloudflare answered with {self.scrub(result.get("model"))}, not {spec.remote}.')

    def daily(self, refused):
        return super().daily(refused) or 'neuron' in refused.message.lower() or refused.kind in (4006, '4006')

    def neurons(self, spec, usage):
        """From the tokens and the published rates, or Cloudflare's own count in the answer when that is more."""
        counted = super().neurons(spec, usage)
        reported = _number(usage.get('neurons'))
        return counted if reported is None or counted is None else max(counted, reported)


PROVIDERS = {provider.name: provider for provider in (Groq(), OpenRouter(), Cloudflare())}


# ---- the model -----------------------------------------------------------------------------------------------------

class CloudModel:
    """The resume_bot model interface (generate, derive, runtime) for one free cloud model. ``local``: a function
    returning the default model's client on this laptop; ``chain``: the cloud models to try before it."""

    profile = None  # nothing to unload when a job ends

    def __init__(self, spec, root, local, chain=(), max_tokens=4096, deadline=600, num_ctx=None, timeout=TIMEOUT,
                 first=True):
        self.spec = spec if isinstance(spec, Spec) else SPECS[spec]
        self.provider = PROVIDERS[self.spec.provider]
        self.model = self.spec.name
        self.url = self.provider.host
        self.root = Path(root)
        self.local = local
        self.chain = tuple(chain)
        self.max_tokens = max_tokens
        self.deadline = deadline
        self.num_ctx = num_ctx
        self.timeout = timeout
        self.first = first
        self.ledger = Ledger(self.root)
        self.pool = self.provider.name

    def derive(self, max_tokens=None, deadline=None, num_ctx=None):
        return CloudModel(self.spec, self.root, self.local, self.chain, max_tokens or self.max_tokens,
                          deadline or self.deadline, num_ctx or self.num_ctx, self.timeout, self.first)

    def runtime(self):
        return None  # nothing runs on this laptop's GPU

    def generate(self, prompt, schema=None, on_progress=None):
        identity = privacy.current()
        state = identity.state.setdefault(self.model, {}) if identity is not None else {}
        try:
            if state.get('fallback'):
                raise Fallback(state['fallback'], outcome='skipped')
            try:
                return self._generate(prompt, schema, on_progress, identity, state)
            except (KeyError, IndexError, TypeError, AttributeError, sqlite3.Error) as error:
                raise Fallback(f'{self.spec.short} could not be used ({type(error).__name__}).') from error
        except Fallback as reason:
            if reason.sticky:
                state['fallback'] = str(reason)
            return self._move_on(prompt, schema, on_progress, reason, identity)

    def _move_on(self, prompt, schema, on_progress, reason, identity):
        if reason.outcome != 'local' and self.chain:
            target = CloudModel(self.chain[0], self.root, self.local, self.chain[1:], self.max_tokens, self.deadline,
                                self.num_ctx, self.timeout, first=False)
        else:
            target = self.local(self.max_tokens, self.deadline, self.num_ctx)
        if reason.outcome not in ('skipped', 'unconfigured', 'privacy'):
            # 'local': a document read before its candidate is known, which never leaves this laptop.
            try:
                self.ledger.record(self.spec, self.pool, 'local' if reason.outcome == 'local' else 'fallback',
                                   job=getattr(identity, 'job', None), detail=self.provider.scrub(reason))
            except sqlite3.Error:
                pass  # the request still runs; the job's record says it moved
        active = active_stage()
        if active is not None:
            execution, row = active
            move = {'from': self.model, 'to': target.model, 'reason': self.provider.scrub(reason)}
            if reason.outcome != 'skipped':
                # Every move of the step, with its reason ("no Cloudflare key", "daily limit", ...).
                moves = row.setdefault('model_fallbacks', [])
                if not any(item['from'] == move['from'] and item['to'] == move['to'] for item in moves):
                    moves.append(move)
            if self.first:
                # The selected model's move: why it did not run, and (updated along the chain) where it ran instead.
                if reason.outcome != 'skipped' or 'model_fallback' not in row:
                    row['model_fallback'] = dict(move)  # its own copy: "to" follows the chain
                else:
                    row['model_fallback']['to'] = target.model
                total(row, 'fallback_requests', 1)  # requests that did not run on the selected model
            elif row.get('model_fallback'):
                row['model_fallback']['to'] = target.model
            execution.publish()
        if isinstance(target, CloudModel):
            return target.generate(prompt, schema, on_progress)
        from .ollama import generate
        return generate(target, prompt, schema, on_progress)

    def _generate(self, prompt, schema, on_progress, identity, state):
        spec, provider = self.spec, self.provider
        credentials = provider.credentials()
        if credentials is None:
            raise Fallback(f'{spec.short}: no {provider.label} key is set ({", ".join(provider.variables)}).',
                           outcome='unconfigured')
        if identity is None or not identity.known:
            raise Fallback(f'Candidate documents are read on this laptop: {spec.short} receives only a known '
                           'candidate’s facts, with personal details withheld.', sticky=False, outcome='local')
        if spec.synthetic_only and not identity.synthetic:
            raise Fallback(f'{spec.short} is for the fictional test candidates only: its provider keeps what is '
                           'sent, so a real candidate’s facts never go there.', outcome='privacy')
        pool = self.pool = provider.pool(spec, credentials)
        blocked = self.ledger.blocked(pool)
        if blocked is not None:
            raise Fallback(f'{spec.short} reached a free limit: {blocked[1]}')
        if 'admitted' not in state:
            # A job's later stages (its sections, after the candidate confirms the drafts) run in a scope of their own:
            # they stay on the model the job began on, rather than asking again for a whole resume's quota.
            job = getattr(identity, 'job', None)
            began = self.ledger.began(pool, spec.name, job) if job else None
            if isinstance(began, str):
                raise Fallback(f'This resume began on another model ({began}), so it stays there.', outcome='admission')
            if began is None:
                left, need = provider.left(self.ledger, spec, pool), provider.need(self.ledger, spec)
                if provider.resumes(left, need) < 1:
                    raise Fallback(f'{spec.short}’s free quota for today ({_quota(left)}) cannot finish a resume, '
                                   f'which needs about {_quota(need)}.', outcome='admission')
            state['admitted'] = time.time()
        provider.check(self, spec, credentials, pool)
        text, mapping = identity.redact(prompt)
        system = SYSTEM
        if schema is not None and (spec.json_mode == 'prompt'):
            system += ' The JSON object must match this JSON schema: ' + json.dumps(schema)
        estimate = int((len(system) + len(text) + len(json.dumps(schema) if schema else '')) / CHARS_PER_TOKEN) + 60
        answer = min(self.max_tokens + spec.reasoning_tokens, spec.max_output, provider.room(spec, estimate))
        if answer < MIN_ANSWER_TOKENS:
            raise Fallback(f'This request (about {estimate:,} tokens) does not fit {spec.short}’s free limit of '
                           f'{provider.limits.get("tokens_per_minute", 0):,} tokens a minute.', sticky=False,
                           outcome='too_large')
        provider.affordable(self.ledger, spec, pool, estimate, answer)
        body = provider.body(spec, system, text, schema, answer)
        started = time.monotonic()
        if on_progress is not None:
            on_progress({'phase': 'waiting', 'chars': 0, 'chunks': 0, 'elapsed': 0.0})
        result, usage = self._send(credentials, body, estimate + min(answer, 1000), identity, schema)
        content = result['choices'][0]['message'].get('content') or ''
        parsed = json_object(content)
        if parsed is None:
            raise Fallback(f'{spec.short} did not answer with a JSON object.', sticky=False)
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

    # ---- requests --------------------------------------------------------------------------------------------------

    def _open(self, request):
        job = cancellation.active()
        cancellation.check()
        return job.open(request, self.timeout) if job else urlopen(request, timeout=self.timeout)

    def _call(self, credentials, request):
        try:
            with self._open(request) as response:
                headers = {name.lower(): value for name, value in response.headers.items()}
                result = json.load(response)
        except HTTPError as error:
            cancellation.check()
            headers = {name.lower(): value for name, value in (error.headers or {}).items()}
            try:
                payload = json.loads(error.read().decode('utf-8', 'replace'))
            except (OSError, ValueError, AttributeError):
                payload = {}
            detail = payload.get('error') if isinstance(payload, dict) else None
            if detail is None and isinstance(payload, dict) and isinstance(payload.get('errors'), list):
                detail = (payload['errors'] or [{}])[0]  # Cloudflare's own error list
            message = detail.get('message') if isinstance(detail, dict) else detail
            kind = detail.get('code') if isinstance(detail, dict) else None
            raise _Refused(error.code, self.provider.scrub(message or error.reason or '', credentials), headers,
                           kind) from None
        except (URLError, TimeoutError, OSError, ValueError) as error:
            cancellation.check()
            raise _Failed(self.provider.scrub(getattr(error, 'reason', error), credentials)) from None
        return result, headers

    def _get(self, credentials, path):
        request = Request(self.provider.url(credentials) + path, method='GET',
                          headers=self.provider.headers(credentials))
        try:
            return self._call(credentials, request)[0]
        except _Refused as refused:
            if refused.code in (401, 403):
                raise Fallback(f'{self.provider.label} refused the key ({refused.code}).') from None
            raise Fallback(f'{self.provider.label} could not confirm its free plan ({refused.code}: '
                           f'{refused.message}).', sticky=refused.code < 500) from None
        except _Failed as failed:
            raise Fallback(f'{self.provider.label} could not be reached ({failed}).') from None

    def _post(self, credentials, body):
        """(answer, headers, seconds) of one request; _Refused or _Failed when there is none."""
        request = Request(self.provider.url(credentials) + '/chat/completions', data=json.dumps(body).encode('utf-8'),
                          method='POST', headers=self.provider.headers(credentials))
        started = time.monotonic()
        result, headers = self._call(credentials, request)
        if isinstance(result, dict) and isinstance(result.get('result'), dict) and 'choices' not in result:
            result = result['result']  # Cloudflare's envelope, when it wraps the answer
        if not isinstance(result, dict) or not result.get('choices'):
            raise _Failed(f'{self.provider.label} returned an answer without choices.')
        return result, headers, time.monotonic() - started

    def _send(self, credentials, body, estimate, identity, schema):
        """Send with the per-minute limits respected; retry what can succeed when repeated."""
        spec, provider, pool = self.spec, self.provider, self.pool
        job = getattr(identity, 'job', None)
        attempts, failures = 0, 0
        while True:
            attempts += 1
            self._pace(estimate)
            active = active_stage()
            telemetry = self._telemetry_start(active)
            try:
                result, headers, seconds = self._post(credentials, body)
            except _Refused as refused:
                self._telemetry_end(active, telemetry, None, None, failed=True)
                self.ledger.record(spec, pool, 'limit' if refused.code == 429 else 'error', job=job,
                                   reported=provider.parse(refused.headers), detail=f'{refused.code} {refused.message}')
                if refused.code == 429:
                    if provider.daily(refused):
                        self.ledger.block(pool, provider.until(refused, time.time()), refused.message)
                        raise Fallback(f'{spec.short} reached a free daily limit ({provider.label}: '
                                       f'{refused.message})') from None
                    if attempts > 4:
                        raise Fallback(f'{provider.label} kept refusing requests for its per-minute limit.',
                                       sticky=False) from None
                    wait = _seconds(refused.headers.get('retry-after')) or 10.0
                    self._sleep(min(wait, 60.0) + 0.5, cancellation.active())
                    continue
                if refused.code == 402:
                    raise Fallback(f'{provider.label} asked for payment ({refused.message}); ResumeOps uses only '
                                   'free plans.') from None
                if refused.code in (401, 403):
                    raise Fallback(f'{provider.label} refused the key ({refused.code}).') from None
                if refused.code == 413 or 'too large' in refused.message.lower():
                    raise Fallback(f'This request is too large for {spec.short}’s free limits.', sticky=False) from None
                if refused.code in (400, 422) and 'response_format' in body:
                    # The answer did not match the schema, or the model does not take it: once more with less.
                    if body['response_format']['type'] == 'json_schema':
                        body = {**body, 'response_format': {'type': 'json_object'}}
                    else:
                        body = {key: value for key, value in body.items() if key != 'response_format'}
                    if schema is not None and 'JSON schema' not in body['messages'][0]['content']:
                        body['messages'] = [{'role': 'system', 'content': body['messages'][0]['content'] +
                                             ' The JSON object must match this JSON schema: ' + json.dumps(schema)},
                                            body['messages'][1]]
                    continue
                if refused.code >= 500 and failures < 1:
                    failures += 1
                    self._sleep(3.0, cancellation.active())
                    continue
                raise Fallback(f'{provider.label} could not answer ({refused.code}: {refused.message}).',
                               sticky=refused.code not in (400, 422)) from None
            except _Failed as failed:
                self._telemetry_end(active, telemetry, None, None, failed=True)
                self.ledger.record(spec, pool, 'error', job=job, detail=str(failed))
                if failures < 1:
                    failures += 1
                    self._sleep(3.0, cancellation.active())
                    continue
                raise Fallback(f'{provider.label} could not be reached ({failed}).') from None
            usage = result.get('usage') or {}
            choice = result['choices'][0]
            length = choice.get('finish_reason') == 'length'
            reported = provider.parse(headers)
            counted = usage
            if not all(isinstance(usage.get(field), (int, float)) for field in ('prompt_tokens', 'completion_tokens')):
                # No token counts in the answer: count it as large as it could have been, so the day's neurons are
                # never under-counted.
                counted = {'prompt_tokens': estimate, 'completion_tokens': body[provider.answer_field]}
            self.ledger.record(spec, pool, 'retry' if length else 'ok', job=job, usage=usage, seconds=seconds,
                               reported=reported, neurons=provider.neurons(spec, counted))
            self._telemetry_end(active, telemetry, result, usage)
            provider.observe(self, spec, credentials, pool, reported, result)
            if length:
                key = provider.answer_field
                larger = min(body[key] * 2, spec.max_output, provider.room(spec, estimate))
                if larger <= body[key]:
                    raise Fallback(f'{spec.short}’s answer did not fit its free token limit.', sticky=False)
                provider.affordable(self.ledger, spec, pool, estimate, larger)
                body = {**body, key: larger}
                continue
            return result, usage

    def _pace(self, estimate):
        """Wait (at most MAX_WAIT seconds) until the per-minute limits leave room for this request. The job's card
        shows the wait."""
        active = active_stage()
        try:
            waited = 0.0
            job = cancellation.active()
            while True:
                wait = min(self.provider.wait(self.ledger, self.spec, self.pool, estimate), 60.0)
                if wait <= 0:
                    return waited
                if waited + wait > MAX_WAIT:
                    raise Fallback(f'{self.provider.label}’s per-minute free limits stayed full for three minutes.',
                                   sticky=False)
                if active is not None and 'ai_request' not in active[1]:
                    execution, row = active
                    row['ai_request'] = {'model': self.model, 'server': self.url, 'provider': self.provider.label,
                                         'started': execution.clock(), 'state': 'limit'}
                    execution.publish()
                self._sleep(wait, job)
                waited += wait
        finally:
            if active is not None and active[1].get('ai_request', {}).get('state') == 'limit':
                active[1].pop('ai_request', None)
                active[0].publish()

    @staticmethod
    def _sleep(seconds, job):
        if job is not None:
            job.wait(seconds)
            job.check()
        else:
            time.sleep(seconds)

    # ---- what the job's record shows -----------------------------------------------------------------------------

    def _telemetry_start(self, active):
        if active is None:
            return None
        execution, row = active
        row['ai_requests'] += 1
        model = row.setdefault('models', {}).setdefault(self.model, {'requests': 0})
        model['requests'] += 1
        model['server'] = self.url
        model['provider'] = self.provider.label
        previous = next((event['last_model'] for event in reversed(execution.events) if event.get('last_model')),
                        None)
        if previous is not None and previous != self.model:
            total(model, 'switches', 1)
        row['last_model'] = self.model
        row['ai_request'] = {'model': self.model, 'server': self.url, 'provider': self.provider.label,
                             'started': execution.clock(), 'state': 'cloud', 'checked': execution.clock()}
        execution.publish()
        return time.monotonic()

    def _telemetry_end(self, active, started, result, usage, failed=False):
        if active is None:
            return
        execution, row = active
        with execution.publish_lock:
            row.pop('ai_request', None)
            model = row['models'][self.model]
            if failed:
                total(model, 'failed_requests', 1)
            else:
                if self.provider.answered_by(self.spec, result):
                    model['executed'] = self.model  # the provider named the model in its answer
                    total(model, 'confirmed', 1)
                for field in ('prompt_tokens', 'completion_tokens'):
                    if isinstance(usage.get(field), int):
                        total(model, field, usage[field])
                neurons = self.provider.neurons(self.spec, usage)
                if neurons is not None:
                    total(model, 'neurons', round(neurons, 2))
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


def _quota(values):
    parts = []
    if values.get('requests') is not None:
        parts.append(f'{values["requests"]:,} requests')
    if values.get('tokens') is not None:
        parts.append(f'{values["tokens"]:,} tokens')
    if values.get('neurons') is not None:
        parts.append(f'{values["neurons"]:,.0f} neurons')
    return ', '.join(parts) or 'nothing'


# ---- what the model list shows -------------------------------------------------------------------------------------

def usage(root, spec, credentials=None, now=None):
    """One model's day-by-day use, what its quota has left and how many resumes that is (no log is created)."""
    provider = PROVIDERS[spec.provider]
    ledger = Ledger(root)
    need = provider.need(ledger, spec) if ledger.path.exists() else provider.need(_Empty(), spec)
    if credentials is None or not ledger.path.exists():
        left = {'requests': provider.limits.get('requests_per_day'), 'tokens': provider.limits.get('tokens_per_day'),
                'neurons': getattr(provider, 'CAP', None)}
        return {'today': time.strftime('%Y-%m-%d'), 'history': [], 'left': {**left,
                'resumes': provider.resumes(left, need)}, 'per_resume': need, 'reported': None,
                'blocked_until': None, 'last_fallback': None}
    pool = provider.pool(spec, credentials)
    left = provider.left(ledger, spec, pool, now)
    history, last = ledger.history(spec.name, now=now)
    blocked = ledger.blocked(pool, now)
    reported = ledger.reported(pool, now=now)
    return {'today': time.strftime('%Y-%m-%d', time.localtime(now or time.time())), 'history': history,
            'left': {**left, 'resumes': provider.resumes(left, need)}, 'per_resume': need,
            'reported': None if reported is None else {k: v for k, v in reported.items() if k != 'row'},
            'blocked_until': None if blocked is None else {'until': blocked[0], 'reason': blocked[1]},
            'last_fallback': last}


class _Empty:
    @staticmethod
    def per_resume(model):
        return None


def status(root, spec):
    """What the model list shows of one cloud model: its provider's keys and plan, its limits, use and fallbacks."""
    provider = PROVIDERS[spec.provider]
    credentials = provider.credentials()
    ledger = Ledger(root)
    try:
        facts = provider.status(ledger, credentials)
        used = usage(root, spec, credentials)
    except sqlite3.Error:
        facts, used = provider.status(_NoLedger(), credentials), None
    shared = [other.name for other in CATALOG if other.provider == spec.provider and other.name != spec.name]
    return {**facts, 'provider': provider.label, 'key': credentials is not None, 'limits': dict(provider.limits),
            'cap': getattr(provider, 'CAP', None), 'shared_with': shared if spec.provider != 'groq' else [],
            'synthetic_only': spec.synthetic_only, 'preview': spec.preview, 'source': spec.source,
            'chain': list(chain(spec.name)), 'usage': used}


class _Missing:
    @staticmethod
    def exists():
        return False


class _NoLedger:
    path = _Missing()
