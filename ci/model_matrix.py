"""Model matrix: every catalog model on the same fictional candidates, end to end. Not part of CI.

Each job is a real automation job, as an operator submits it: the source text goes through AI extraction, role
tailoring, drafting and verification with the chosen model (pinned at submission), then the builder makes and checks
the local PDF. It runs in a scratch workspace, never on candidate data and never with MongoDB. The default model uses
the production GPU gate (as the deploy acceptance does); the other models use their own gate and a scratch dedicated
Ollama port, so production work is never blocked. Overleaf is not used: it signs in with the production watcher's
browser profile.

Run on the RTX host (results append to <out>/results.jsonl; a rerun skips finished jobs):

    python ci/model_matrix.py --out C:/Users/codet/ResumeOpsModelMatrix [--models a,b] [--candidates k1,k2]
"""
import argparse
import base64
import ctypes
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests' / 'fixtures' / 'model_matrix.json'
PRODUCTION = Path(r'C:\Users\codet\AI_Resume_Builder_v2_Windows')
CONFIG = Path(r'C:\Users\codet\ResumeOpsDashboard\dashboard-config.json')
# The scratch ResumeOps servers: the one without flash attention (phi4:14b) listens on PORT + 1. Production's own
# use 11440 and 11441, so a matrix on 11441 answered production's phi4:14b requests (17 Dec 2026).
PORT = 11450
ORDER = ('qwen2.5:7b', 'qwen3:8b', 'granite4.1:8b', 'qwen3.5:9b', 'phi4:14b', 'qwen3:14b',
         'qwen3:30b-a3b-instruct-2507-q4_K_M', 'gemma4:26b-a4b-it-qat', 'mistral-small3.2:24b',
         'qwen3.6:27b-q4_K_M', 'gemma4:31b-it-qat')
# Same technology, other spellings: not an invented skill.
ALIASES = {'amazon web services': ('aws',), 'aws': ('amazon web services',), 'react.js': ('react',),
           'react': ('react.js',), 'node.js': ('node',), 'microsoft azure': ('azure',), 'azure': ('microsoft azure',),
           'google cloud platform': ('gcp',), 'spring': ('spring boot',), 'restful apis': ('rest api', 'rest apis'),
           'rest apis': ('rest api',), 'ci/cd': ('jenkins', 'github actions', 'ci/cd pipelines'),
           'unit testing': ('junit', 'pytest', 'xunit', 'jest', 'unit test'), 'sql': ('mysql', 'postgresql', 'sql server'),
           'apache spark': ('spark',), 'apache airflow': ('airflow',), 'apache kafka': ('kafka',),
           'selenium': ('selenium webdriver',), 'c#': ('c#',), '.net core': ('.net',), 'asp.net': ('asp.net core',),
           'html5': ('html',), 'css3': ('css',), 'javascript (es6+)': ('javascript',), 'redux': ('redux toolkit',),
           'git': ('github',), 'github': ('git',), 'linux': ('linux',), 'power bi': ('power bi',)}


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def slug(text):
    return re.sub(r'[^A-Za-z0-9]+', '-', text).strip('-').lower()


def installed_models():
    for attempt in range(3):
        try:
            with urlopen('http://127.0.0.1:11434/api/tags', timeout=30) as response:
                return {item.get('name') or item.get('model') for item in json.load(response).get('models', [])}
        except (OSError, ValueError):
            time.sleep(10)
    return set()


# ---- one job (worker process) -------------------------------------------------------------------------------------

class Meter:
    """Samples memory every few seconds: free RAM, commit, GPU memory, the model's resident size and (for the dedicated
    server) its runner's private bytes and working set."""

    def __init__(self, model, url, root):
        from resume_bot import model_runtime
        self.runtime, self.model, self.url, self.root = model_runtime, model, url, root
        self.peak, self.low, self.samples = {}, {}, 0
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def note(self, key, value, low=False):
        if isinstance(value, (int, float)):
            table = self.low if low else self.peak
            table[key] = min(table.get(key, value), value) if low else max(table.get(key, value), value)

    def runners(self):
        found = []
        for port in (PORT, PORT + 1):  # the scratch server, and the one without flash attention (phi4:14b)
            try:
                parent = int((self.root / '.resumeops-ollama' / f'server-{port}.pid').read_text())
            except (OSError, ValueError):
                continue
            found += [pid for pid, exe in self.runtime._children(parent) if 'ollama' not in exe.lower()]
        return found

    @staticmethod
    def process_memory(pid):
        class Counters(ctypes.Structure):
            _fields_ = [('cb', ctypes.c_ulong), ('faults', ctypes.c_ulong), ('peak_ws', ctypes.c_size_t),
                        ('ws', ctypes.c_size_t), ('qpp', ctypes.c_size_t), ('qp', ctypes.c_size_t),
                        ('qnpp', ctypes.c_size_t), ('qnp', ctypes.c_size_t), ('pagefile', ctypes.c_size_t),
                        ('peak_pagefile', ctypes.c_size_t), ('private', ctypes.c_size_t)]
        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(0x1000 | 0x0010, False, pid)
        if not handle:
            return None
        try:
            counters = Counters()
            counters.cb = ctypes.sizeof(Counters)
            if not ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return None
            return {'private': counters.private, 'working_set': counters.ws, 'peak_working_set': counters.peak_ws}
        finally:
            kernel.CloseHandle(handle)

    def run(self):
        while not self.stop.is_set():
            self.samples += 1
            memory = self.runtime.system_memory() or {}
            self.note('ram_available', memory.get('ram_available'), low=True)
            self.note('commit_available', memory.get('commit_available'), low=True)
            gpu = self.runtime.gpu_memory()
            if gpu:
                self.note('gpu_used', gpu[1])
            for item in self.runtime.resident(self.url) or []:
                if item.get('name') == self.model:
                    self.note('model_size', item.get('size'))
                    self.note('model_vram', item.get('size_vram'))
            for pid in self.runners() if self.url.endswith(str(PORT)) else []:
                usage = self.process_memory(pid)
                if usage:
                    self.note('runner_private', usage['private'])
                    self.note('runner_working_set', usage['working_set'])
                    self.note('runner_peak_working_set', usage['peak_working_set'])
            self.stop.wait(3)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join(10)


def pdf_text(pdf):
    result = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True, encoding='utf-8', timeout=60)
    return result.stdout if result.returncode == 0 else ''


def normalized(text):
    return re.sub(r'\s+', ' ', text.replace('\u2013', '-').replace('\u2014', '-')).casefold()


def mentions(text, term):
    return re.search(r'(?<![a-z0-9])' + re.escape(term.casefold()) + r'(?![a-z0-9])', text) is not None


def quality(candidate, text, roles):
    """Accuracy against the source, terms the source never named, and claimed results."""
    source, pdf = normalized(candidate['source']), normalized(text)
    expected = candidate['expected']
    checks = {'name': mentions(pdf, expected['name']), 'email': expected['email'].casefold() in pdf,
              'companies': [company for company in expected['companies'] if not mentions(pdf, company)],
              'institution': mentions(pdf, expected['institution'])}
    skills = [skill for skill in expected['skills'] if mentions(pdf, skill)]
    lexicon = {term for role in roles.values() for term in role.get('keywords', []) if len(term) > 1}
    unsupported = sorted(term for term in lexicon if mentions(pdf, term) and not mentions(source, term)
                         and not any(mentions(source, alias) for alias in ALIASES.get(term.casefold(), ())))
    numbers = re.findall(r'\d+(?:\.\d+)?\s?(?:%|percent|x\b|\+ (?:users|clients|customers))|\$\s?\d[\d,.]*[kmb]?', pdf)
    return {'facts_ok': checks['name'] and checks['email'] and not checks['companies'] and checks['institution'],
            'missing_companies': checks['companies'], 'name': checks['name'], 'email': checks['email'],
            'institution': checks['institution'], 'skills_found': len(skills), 'skills_expected': len(expected['skills']),
            'unsupported_terms': unsupported, 'claimed_results': sorted(set(numbers))}


def worker(out, model, key):
    sys.path[:0] = [str(ROOT / 'dashboard'), str(ROOT)]
    from resume_dashboard import Workspace
    from automation_jobs import AutomationJobs
    from resume_bot.automation import CONSENT_VERSION
    from resume_bot import ollama as ollama_module, model_runtime
    from resume_bot.pipeline import scan
    from resume_bot.workflow import ROLES, load_roles

    candidate = next(item for item in read_json(FIXTURE)['candidates'] if item['key'] == key)
    root = out / 'root'
    root.mkdir(parents=True, exist_ok=True)
    workspace = Workspace(root, 'qwen2.5:7b', ROOT)
    workspace.model_settings.update(model)
    calls = {'count': 0, 'errors': [], 'seconds': 0.0}
    original = ollama_module.Ollama.generate

    def counted(self, *args, **kwargs):
        started = time.monotonic()
        calls['count'] += 1
        try:
            return original(self, *args, **kwargs)
        except Exception as error:
            calls['errors'].append(f'{type(error).__name__}: {error}'[:300])
            raise
        finally:
            calls['seconds'] += time.monotonic() - started
    ollama_module.Ollama.generate = counted

    jobs = AutomationJobs(workspace)
    owner = hashlib.sha256(f'matrix|{model}|{key}|{time.time()}'.encode()).hexdigest()
    payload = {'role': candidate['role'], 'consent': CONSENT_VERSION, 'extension': 'txt',
               'document': base64.b64encode(candidate['source'].encode()).decode()}
    url = model_runtime.endpoint(model)
    progress = out / 'jobs' / slug(model) / key / 'progress.json'
    progress.parent.mkdir(parents=True, exist_ok=True)
    report = {'model': model, 'candidate': key, 'role': candidate['role'], 'started': time.time(), 'answers': []}
    started = time.monotonic()
    def builder_pass():
        # What the watcher does on the host: it reports itself healthy (jobs are prepared only while a builder is
        # ready) and builds whatever was handed off.
        scan(workspace.inbox, workspace.output, once=True, automate=True, overleaf=False)

    builder_pass()
    with Meter(model, url, root) as meter:
        identifier = jobs.enqueue(owner, payload)
        answered, last_pass = 0, time.monotonic()
        while True:
            if time.monotonic() - last_pass > 300:
                builder_pass()
                last_pass = time.monotonic()
            entry = next((job for job in jobs.list(owner) if job['id'] == identifier), None)
            status = entry and entry['status']
            with __import__('contextlib').closing(jobs.connection()) as db:
                stored = db.execute('SELECT status FROM automation WHERE owner=? AND id=?', (owner, identifier)).fetchone()
            if stored and stored['status'] == 'handed_off':
                status = 'handed_off'  # the list shows the builder's progress instead; build it now
            progress.write_text(json.dumps({'status': status, 'stage': entry and entry.get('stage'),
                                            'seconds': round(time.monotonic() - started), 'calls': calls['count']}),
                                encoding='utf-8')
            if status == 'needs_input':
                if answered >= 6:
                    report.update(status='failed', failure='Asked for input more than six times.')
                    break
                answers = {}
                for question in entry['questions']:
                    value = question.get('value')
                    if question['field'] == 'skills':
                        # Only the candidate's own skills are confirmed: nothing the source never named is added.
                        items = value if isinstance(value, list) else [s.strip() for s in str(value or '').split(',')]
                        own = [s for s in items if s and mentions(normalized(candidate['source']), s)]
                        value = own if isinstance(value, list) else ', '.join(own)
                    elif question['field'] == 'bullets':
                        # The suggested lines are the model's work being compared: those that state nothing beyond the
                        # candidate's details are ticked, as a candidate who did that work would.
                        ask = set(question.get('confirm_facts') or [])
                        offered = zip(question.get('suggestions') or [], question.get('suggestion_facts') or [])
                        value = '\n'.join(filter(None, [value, *(line for line, added in offered if not ask & set(added))]))
                    elif question['field'] == 'source_text':
                        report.update(status='failed', failure='Extraction missed basic facts: ' + question['label'])
                        break
                    answers[question['id']] = value if value is not None else ''
                if report.get('status') == 'failed':
                    break
                decisions = [{'include': False} for _ in entry.get('proposals') or []] or None
                report['answers'].append([question['label'] for question in entry['questions']])
                jobs.answer(owner, identifier, answers, decisions=decisions)
                answered += 1
            elif status == 'handed_off' or (status == 'blocked' and entry.get('stage') == 'Checking verified outputs'):
                # Handed to the builder, or already built by a builder pass (without Overleaf, which the matrix does
                # not use, the dashboard reports the Overleaf copy missing; the builder's own record is read below).
                break
            elif status in ('blocked', None):
                report.update(status='failed', failure=(entry or {}).get('error') or 'The job disappeared.')
                break
            time.sleep(3)
        report['prepare_seconds'] = round(time.monotonic() - started, 1)
        if report.get('status') != 'failed':
            build = time.monotonic()
            builder_pass()
            report['build_seconds'] = round(time.monotonic() - build, 1)
        jobs.stop()
    report['total_seconds'] = round(time.monotonic() - started, 1)
    report['memory'] = {'peak': meter.peak, 'low': meter.low, 'samples': meter.samples}
    report['ai_calls'] = calls['count']
    report['ai_errors'] = calls['errors']
    report['ai_seconds'] = round(calls['seconds'], 1)
    with __import__('contextlib').closing(jobs.connection()) as db:
        row = db.execute('SELECT job, ai_model, execution FROM automation WHERE owner=? AND id=?',
                         (owner, identifier)).fetchone()
    report['pinned_model'] = row['ai_model'] if row else None
    report['stages'] = [{'key': event.get('key'), 'status': event.get('status'), 'seconds': event.get('seconds')}
                        for event in json.loads(row['execution'] or '[]')] if row else []
    report['runtime'] = (read_json(root / '.resumeops-ollama-runtime.json') or {}).get(model)
    if report.get('status') != 'failed':
        state = read_json(workspace.private_inbox / '.resume-bot-state.json') or {}
        record = next((value for name, value in state.items() if row and row['job'] and row['job'] in name), None)
        if not record or record.get('status') != 'ok':
            report.update(status='failed', failure='Build failed: ' + str((record or {}).get('error') or 'no record'))
        else:
            folder = Path(record['output'])
            result = read_json(folder / 'result.json') or {}
            pdf = folder / 'resume.pdf'
            text = pdf_text(pdf) if pdf.is_file() else ''
            load_roles()
            checks = result.get('pdf_checks') or {}
            report.update(status='completed', output=str(folder), build_model=result.get('model'),
                          pages=checks.get('pages'), required_facts=checks.get('required_facts_present'),
                          ats=result.get('ats'), pdf_bytes=pdf.stat().st_size if pdf.is_file() else 0,
                          quality=quality(candidate, text, ROLES), latex=(folder / 'resume.tex').is_file())
            if report['pinned_model'] != model or report['build_model'] not in (model, None):
                report.update(status='failed', failure=f"Another model answered: {report['build_model']}")
    report['finished'] = time.time()
    print('MATRIX-RESULT ' + json.dumps(report), flush=True)


PROBE_PROMPT = ('Return only a JSON object with the keys "name" (the string "Test Person"), "role" (the string '
                '"Java Backend Developer") and "skills" (an array of exactly five strings: Java, Spring Boot, SQL, '
                'Docker, Git). Add nothing else.')


def probe(out, model):
    """One small JSON generation through the real runtime: does the model load here, how fast, in how much memory."""
    sys.path[:0] = [str(ROOT)]
    from resume_bot import model_runtime
    from resume_bot.model_settings import ModelSettings

    root = out / 'root'
    root.mkdir(parents=True, exist_ok=True)
    ai = ModelSettings(root, 'qwen2.5:7b').client(model)
    report = {'model': model, 'started': time.time(), 'server': 'resumeops' if getattr(ai, 'profile', None) else 'shared'}
    started = time.monotonic()
    with Meter(model, model_runtime.endpoint(model), root) as meter:
        try:
            answer = ai.generate(PROBE_PROMPT)
            report['answer'] = answer
            report['json_valid'] = (isinstance(answer, dict) and answer.get('name') == 'Test Person' and
                                    [str(s).casefold() for s in answer.get('skills') or []] ==
                                    ['java', 'spring boot', 'sql', 'docker', 'git'])
            report['status'] = 'loaded'
        except Exception as error:
            report.update(status='failed', failure=f'{type(error).__name__}: {error}'[:600])
        finally:
            report['seconds'] = round(time.monotonic() - started, 1)
            model_runtime.release(ai)
    report['memory'] = {'peak': meter.peak, 'low': meter.low, 'samples': meter.samples}
    report['runtime'] = (read_json(root / '.resumeops-ollama-runtime.json') or {}).get(model)
    print('MATRIX-RESULT ' + json.dumps(report), flush=True)


# ---- the matrix (parent process) -----------------------------------------------------------------------------------

def unload(model):
    body = json.dumps({'model': model, 'keep_alive': 0}).encode()
    for port in (PORT, PORT + 1):
        try:
            urlopen(Request(f'http://127.0.0.1:{port}/api/generate', data=body,
                            headers={'Content-Type': 'application/json'}), timeout=60).close()
        except OSError:
            pass


def skip_reason(results, model, key, first, hours, probe=False):
    """Why the job (model, key) is not run, or None. A model whose first job ran out of time is not given the others;
    a timeout on a later job skips nothing (qwen3:8b's dotnet job was skipped after its qa-automation job timed out,
    17 Dec 2026)."""
    if probe or key == first:
        return None
    if any(row['model'] == model and row['candidate'] == first and row['status'] == 'timeout' for row in results):
        return f'Not run: its first job did not finish within {hours:g} h.'
    return None


def environment(out, model):
    env = {key: value for key, value in os.environ.items() if not key.startswith('RESUMEOPS_MONGODB')}
    tools = (read_json(CONFIG) or {}).get('tool_paths', [])
    env.update(PYTHONUTF8='1', OLLAMA_URL='http://127.0.0.1:11434', RESUMEOPS_OLLAMA_PORT=str(PORT),
               PATH=os.pathsep.join([*tools, env.get('PATH', '')]),
               RESUMEOPS_GPU_GATE=str(PRODUCTION / '.resumeops-gpu') if model == 'qwen2.5:7b' else str(out / 'gate'))
    env.pop('RESUMEOPS_OLLAMA_DEDICATED', None)
    return env


def summarize(out, results, models, candidates):
    lines = ['# ResumeOps model matrix', '', f'Updated {time.strftime("%Y-%m-%d %H:%M")}. Fictional candidates from '
             '`tests/fixtures/model_matrix.json`; one row per model. Times are wall-clock minutes per resume.', '',
             '| Model | Done | Failed | Not run | Median min | Facts exact | Skills kept | Unsupported terms | '
             'Claimed results | ATS median | Peak VRAM GB | Peak runner RAM GB | Mode | GPU layers |',
             '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    table = {}
    for model in models:
        rows = [row for row in results if row['model'] == model]
        done = [row for row in rows if row['status'] == 'completed']
        failed = [row for row in rows if row['status'] != 'completed']
        median = lambda values: sorted(values)[len(values) // 2] if values else None
        minutes = median([row['total_seconds'] / 60 for row in done])
        facts = sum(1 for row in done if row['quality']['facts_ok'])
        kept = sum(row['quality']['skills_found'] for row in done)
        expected = sum(row['quality']['skills_expected'] for row in done)
        unsupported = sum(len(row['quality']['unsupported_terms']) for row in done)
        claims = sum(len(row['quality']['claimed_results']) for row in done)
        ats = lambda row: (row.get('ats') or {}).get('ats_readiness', (row.get('ats') or {}).get('score'))
        scores = [ats(row) for row in done if ats(row) is not None]
        vram = max([row['memory']['peak'].get('model_vram') or 0 for row in rows] or [0]) / 1e9
        ram = max([row['memory']['peak'].get('runner_private') or 0 for row in rows] or [0]) / 1e9
        plan = next((row.get('runtime') or {} for row in reversed(rows) if row.get('runtime')), {})
        last = plan.get('last_plan') or {}
        table[model] = {'done': len(done), 'failed': len(failed), 'median_minutes': minutes, 'facts_exact': facts,
                        'skills_kept': kept, 'skills_expected': expected, 'unsupported_terms': unsupported,
                        'claimed_results': claims, 'ats_median': median(scores), 'peak_vram_gb': vram,
                        'peak_runner_private_gb': ram, 'mode': last.get('mode'), 'gpu_layers': last.get('gpu_layers'),
                        'layers': last.get('layers'), 'eval_tps': plan.get('eval_tps'),
                        'failures': [row.get('failure') for row in failed]}
        cell = lambda value, digits=1: '-' if value is None else (f'{value:.{digits}f}' if isinstance(value, float) else str(value))
        lines.append(f'| {model} | {len(done)} | {len(failed)} | {len(candidates) - len(rows)} | {cell(minutes)} | '
                     f'{facts}/{len(done)} | {kept}/{expected} | {unsupported} | {claims} | {cell(median(scores))} | '
                     f'{cell(vram)} | {cell(ram)} | {last.get("mode") or "-"} | '
                     f'{"-" if last.get("gpu_layers") is None else str(last.get("gpu_layers")) + "/" + str(last.get("layers"))} |')
    lines += ['', '## Failures and skipped jobs', '']
    for row in results:
        if row['status'] != 'completed':
            lines.append(f"- {row['model']} / {row['candidate']}: {row['status']}: {row.get('failure')}")
    (out / 'summary.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    (out / 'summary.json').write_text(json.dumps(table, indent=2), encoding='utf-8')


def summarize_probes(out, results, models, keys):
    lines = ['# ResumeOps model probes', '', 'One small JSON answer per model through the production runtime.', '',
             '| Model | Result | Valid JSON | Seconds | Load s | Prompt tok/s | Write tok/s | Mode | GPU layers | '
             'Peak VRAM GB | Peak runner RAM GB | Lowest free RAM GB |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for row in results:
        stats = row.get('runtime') or {}
        plan = stats.get('last_plan') or {}
        peak, low = row['memory'].get('peak', {}), row['memory'].get('low', {})
        number = lambda value, scale=1, digits=1: '-' if value is None else f'{value / scale:.{digits}f}'
        layers = '-' if plan.get('gpu_layers') is None else f"{plan.get('gpu_layers')}/{plan.get('layers')}"
        lines.append(f"| {row['model']} | {row['status']} | {row.get('json_valid', '-')} | {number(row.get('seconds'))} | "
                     f"{number(stats.get('load_seconds'))} | {number(stats.get('prompt_tps'))} | "
                     f"{number(stats.get('eval_tps'), digits=2)} | {plan.get('mode') or row.get('server')} | {layers} | "
                     f"{number(peak.get('model_vram'), 1e9)} | {number(peak.get('runner_private'), 1e9)} | "
                     f"{number(low.get('ram_available'), 1e9)} |")
    failures = [f"- {row['model']}: {row.get('failure')}" for row in results if row['status'] != 'loaded']
    lines += ['', *(['## Failures', '', *failures] if failures else [])]
    (out / 'probes.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--models', default=','.join(ORDER))
    parser.add_argument('--candidates', default='')
    parser.add_argument('--job-hours', type=float, default=6)
    parser.add_argument('--wait-hours', type=float, default=8, help='How long to wait for a model still downloading')
    parser.add_argument('--probe', action='store_true', help='Only load each model and time one small JSON answer')
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--model')
    parser.add_argument('--candidate')
    args = parser.parse_args()
    out = args.out.resolve()
    if args.worker:
        return probe(out, args.model) if args.probe else worker(out, args.model, args.candidate)
    out.mkdir(parents=True, exist_ok=True)
    models = [model.strip() for model in args.models.split(',') if model.strip()]
    keys = [item['key'] for item in read_json(FIXTURE)['candidates']]
    keys = [key for key in keys if not args.candidates or key in args.candidates.split(',')]
    if args.probe:
        keys = ['probe']
    results_path = out / ('probes.jsonl' if args.probe else 'results.jsonl')
    rows = [json.loads(line) for line in results_path.read_text(encoding='utf-8').splitlines()
            if line.strip()] if results_path.exists() else []
    # The latest row of each model and candidate counts; a failed one runs again (after a fix).
    latest = {(row['model'], row.get('candidate', 'probe')): row for row in rows}
    results = [row for key, row in latest.items()
               if row.get('status') not in ('failed', 'skipped', 'not_run') or (key[0] not in models and models)]
    finished = {(row['model'], row.get('candidate', 'probe')) for row in results}
    # A first pass gives every model one measured job before any model gets its second.
    queue = [(model, keys[0]) for model in models] + [(model, key) for model in models for key in keys[1:]]
    queue = [job for job in queue if job not in finished]
    give_up = time.time() + args.wait_hours * 3600
    while queue:
        have = installed_models()
        job = next((item for item in queue if item[0] in have), None)
        if job is None:
            if time.time() > give_up:
                for model, key in queue:
                    results.append({'model': model, 'candidate': key, 'status': 'not_run',
                                    'failure': 'The model was not installed in time.', 'memory': {'peak': {}}})
                break
            print(f'{time.strftime("%H:%M")} waiting for downloads: {sorted({m for m, _ in queue})}', flush=True)
            time.sleep(300)
            continue
        queue.remove(job)
        model, key = job
        reason = skip_reason(results, model, key, keys[0], args.job_hours, args.probe)
        if reason:
            row = {'model': model, 'candidate': key, 'status': 'skipped', 'memory': {'peak': {}}, 'failure': reason}
        else:
            print(f'{time.strftime("%H:%M")} {model} / {key}', flush=True)
            command = [sys.executable, str(Path(__file__).resolve()), '--worker', '--out', str(out),
                       '--model', model, '--candidate', key, *(['--probe'] if args.probe else [])]
            log = out / 'jobs' / slug(model) / key / 'worker.log'
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, 'w', encoding='utf-8') as stream:
                process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=stream, text=True, encoding='utf-8',
                                           env=environment(out, model), cwd=str(ROOT))
                try:
                    output, _ = process.communicate(timeout=args.job_hours * 3600)
                except subprocess.TimeoutExpired:
                    subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True)
                    output, _ = process.communicate()
                    if model != 'qwen2.5:7b':
                        unload(model)
                    last = read_json(log.parent / 'progress.json') or {}
                    row = {'model': model, 'candidate': key, 'status': 'timeout', 'memory': {'peak': {}},
                           'failure': f'Did not finish within {args.job_hours:g} h (last stage: {last.get("stage")}, '
                                      f'{last.get("calls")} AI calls).'}
                else:
                    line = next((text for text in reversed(output.splitlines()) if text.startswith('MATRIX-RESULT ')), '')
                    row = json.loads(line[len('MATRIX-RESULT '):]) if line else {
                        'model': model, 'candidate': key, 'status': 'failed', 'memory': {'peak': {}},
                        'failure': f'The worker exited with {process.returncode}; see {log}'}
                (log.parent / 'stdout.log').write_text(output or '', encoding='utf-8')
        results.append(row)
        with open(results_path, 'a', encoding='utf-8') as stream:
            stream.write(json.dumps(row) + '\n')
        (summarize_probes if args.probe else summarize)(out, results, models, keys)
        print(f'{time.strftime("%H:%M")}   -> {row["status"]} {row.get("total_seconds", "")} {row.get("failure") or ""}',
              flush=True)
    (summarize_probes if args.probe else summarize)(out, results, models, keys)
    # Stop the scratch dedicated servers this matrix started (never the shared service).
    for port in (PORT, PORT + 1):
        try:
            pid = int((out / 'root' / '.resumeops-ollama' / f'server-{port}.pid').read_text())
            subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True)
        except (OSError, ValueError):
            pass
    print('MATRIX DONE', flush=True)


if __name__ == '__main__':
    main()
