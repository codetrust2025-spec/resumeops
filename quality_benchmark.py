"""Before/after resume quality and timing on fictional IT applications, through the real automation path.

    python quality_benchmark.py --code <checkout> --out <folder> [--only name ...] [--fixtures it_roles_truth/minimal]
                                [--reviewer honest|confirm|truth]

For each application in tests/fixtures/it_roles (or another folder of tests/fixtures named by --fixtures; fictional
people only) this runs, with the code of ``--code``: the application as Candidates > Start processing inserts it (source
"intake"), the dashboard's preparation with the live model, the review, the hand-off, and the watcher's build of the
PDF. --reviewer honest (the default) answers the review the way an honest reviewer would (only the candidate's own
values, no suggestion ticked, suggested projects skipped). --reviewer confirm answers it as a fictional candidate who
did every drafted piece of work would: every AI-drafted work line and project detail is kept or ticked (suggested
projects are still skipped and no skill suggestion is ticked, so nothing is printed that is not tied to confirmed
work). --reviewer truth answers it as the fictional person of a ground-truth fixture (tests/fixtures/it_roles_truth:
truth/<name>.json lists every tool they used and the work each job and project really involved): a drafted line or
suggested project detail is ticked only when it is true of them (no tool they never used, no number, no leadership
they never had) and a suggested skill only when they used it; suggested projects are skipped. Each judgement is
recorded in run.json ("verdicts"), which quality_report.py turns into the suggestions' precision. The tiers minimal,
incomplete and detailed give the same people with less or more of their work stated. Every draft offered is recorded
in run.json ("offered"), so the drafts can be judged as well as the PDF. Each run gets its own throwaway
workspace: no MongoDB, no Overleaf upload, nothing in production's inbox or databases. Ollama requests wait in the
same GPU queue as production's (RESUMEOPS_GPU_GATE), so a benchmark never competes with a candidate's job.
--source account submits each application as a signed-in candidate's own request instead: the review is the candidate's,
with what is offered only to them (the readings of their short notes, recommended certifications).

Writes <out>/<name>/run.json (timings, Ollama requests and their answers, the job's notices) beside the PDF and its
text. Evaluate with quality_report.py.

With --model and a free cloud model (resume_bot.cloud.CATALOG, e.g. groq/openai/gpt-oss-120b) the requests go to that
provider's free plan, with the candidates' names and contact details withheld (resume_bot.privacy); the usage log is
<out>/cloud-usage.sqlite. The fixtures are registered as fictional test candidates, so the OpenRouter models (for those
only) can be measured too. Requests past the free limits move along the chain to the next free model and then to
qwen2.5:7b, and are counted as such."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

import claim_judge  # this checkout's judge, for every version measured: an older one has its own copy (--code)

FIXTURES = Path(__file__).resolve().parent / 'tests' / 'fixtures' / 'it_roles'
REVIEWER = {'mode': 'honest'}
OWNER = hashlib.sha256(b'quality-benchmark\0operator').hexdigest()  # owners are hashes, as for a signed-in account
DONE = ('handed_off', 'blocked', 'complete', 'failed')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--code', required=True, type=Path, help='checkout whose resume_bot and dashboard to run')
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--model', default='qwen2.5:7b')
    parser.add_argument('--only', nargs='*')
    parser.add_argument('--tool-path', action='append', default=[], help='folder with pdflatex / pdftotext')
    parser.add_argument('--fixtures', default='it_roles', help='folder of tests/fixtures with the applications')
    parser.add_argument('--reviewer', choices=('honest', 'confirm', 'truth', 'person'), default='honest')
    parser.add_argument('--source', choices=('intake', 'account'), default='intake',
                        help='intake: the operator starts the application (Candidates > Start processing) and reviews it on '
                             "the candidate's behalf; account: the candidate's own request, reviewed by the candidate")
    args = parser.parse_args()
    global FIXTURES
    FIXTURES = FIXTURES.parent / args.fixtures
    REVIEWER['mode'] = args.reviewer
    REVIEWER['source'] = args.source
    code = args.code.resolve()
    sys.path[:0] = [str(code), str(code / 'dashboard')]
    os.environ['PATH'] = os.pathsep.join([*args.tool_path, os.environ.get('PATH', '')])
    for key in [k for k in os.environ if k.startswith('RESUMEOPS_MONGODB')]:
        del os.environ[key]
    os.environ['PYTHONUTF8'] = '1'

    from resume_bot import cloud as cloud_module
    from resume_bot import ollama as ollama_module
    from resume_bot import privacy as privacy_module

    os.environ.setdefault('RESUMEOPS_CLOUD_LEDGER', str(args.out.resolve() / 'cloud-usage.sqlite'))
    privacy_module.register_synthetic(json.loads(path.read_text(encoding='utf-8')) for path in FIXTURES.glob('*.json'))
    args.out.mkdir(parents=True, exist_ok=True)
    calls = []
    original = ollama_module.Ollama._response
    original_cloud = cloud_module.CloudModel._send

    def counted_cloud(self, credentials, body, *rest, **kwargs):
        started = time.monotonic()
        prompt = body['messages'][-1]['content']
        # The whole prompt as sent (fictional candidates only), so a run can show no personal detail left this laptop.
        entry = {'started': time.time(), 'model': self.model, 'prompt_chars': len(prompt),
                 'prompt_head': prompt[:160], 'sent': json.dumps(body, ensure_ascii=False)}
        calls.append(entry)
        try:
            result, usage = original_cloud(self, credentials, body, *rest, **kwargs)
            entry['answer'] = result['choices'][0]['message'].get('content')
            entry['usage'] = usage
            return result, usage
        except BaseException as error:
            entry['error'] = f'{type(error).__name__}: {error}'
            raise
        finally:
            entry['seconds'] = round(time.monotonic() - started, 2)

    def counted(self, prompt, *rest, **kwargs):
        started = time.monotonic()
        entry = {'started': time.time(), 'prompt_chars': len(prompt), 'prompt_head': prompt[:160]}
        calls.append(entry)
        try:
            result = original(self, prompt, *rest, **kwargs)
            entry['answer'] = result
            return result
        except Exception as error:
            entry['error'] = f'{type(error).__name__}: {error}'
            raise
        finally:
            entry['seconds'] = round(time.monotonic() - started, 2)

    ollama_module.Ollama._response = counted
    cloud_module.CloudModel._send = counted_cloud

    names = args.only or sorted(path.stem for path in FIXTURES.glob('*.json'))
    for name in names:
        form = json.loads((FIXTURES / f'{name}.json').read_text(encoding='utf-8'))
        folder = args.out / name
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        calls.clear()
        truth_file = FIXTURES.parent / 'truth' / f'{name}.json'
        REVIEWER['truth'] = json.loads(truth_file.read_text(encoding='utf-8')) if truth_file.is_file() else None
        if args.reviewer == 'truth' and not REVIEWER['truth']:
            raise SystemExit(f'--reviewer truth needs {truth_file}')
        # The candidate's own lines (kept as typed, never judged): everything they wrote in the form.
        REVIEWER['own'] = json.dumps(form, ensure_ascii=False)
        try:
            run = run_one(code, form, args.model, folder, calls)
        except Exception as error:  # noqa: BLE001 - record the failure and go on with the next designation
            import traceback
            run = {'status': 'harness_error', 'error': traceback.format_exc()}
        cloud = [c for c in calls if c.get('model') in cloud_module.SPECS]
        run.update(name=name, role=form['role'], code=str(code), model=args.model, fixtures=args.fixtures,
                   reviewer=args.reviewer,
                   ollama={'requests': len(calls) - len(cloud),
                           'seconds': round(sum(c.get('seconds', 0) for c in calls if c not in cloud), 1),
                           'errors': sum('error' in c for c in calls if c not in cloud)})
        if cloud_module.is_cloud(args.model):
            def summed(items):
                return {'requests': len(items), 'seconds': round(sum(c.get('seconds', 0) for c in items), 1),
                        'errors': sum('error' in c for c in items),
                        'prompt_tokens': sum((c.get('usage') or {}).get('prompt_tokens') or 0 for c in items),
                        'completion_tokens': sum((c.get('usage') or {}).get('completion_tokens') or 0 for c in items)}
            selected = [c for c in cloud if c['model'] == args.model]
            # 'requests' and its tokens: the selected model only (an answer that was refused counts as a request);
            # 'moved': what the selected model did not write, by the model that wrote it.
            run['cloud'] = {**summed(selected), 'model': args.model,
                            'moved': {model: summed([c for c in cloud if c['model'] == model])
                                      for model in sorted({c['model'] for c in cloud} - {args.model})},
                            'local_requests': len(calls) - len(cloud)}
        (folder / 'run.json').write_text(json.dumps({**run, 'calls': calls}, indent=1, default=str), encoding='utf-8')
        print(json.dumps({k: run.get(k) for k in ('name', 'status', 'seconds', 'ollama', 'cloud', 'error')},
                         default=str)[:600],
              flush=True)


def run_one(code, form, model, folder, calls):
    from automation_jobs import INTAKE_SOURCE, AutomationJobs, submission
    from resume_dashboard import Workspace
    from resume_bot.automation import CONSENT_VERSION
    from resume_bot.pipeline import CODE, scan
    from resume_bot.storage import write_json

    # A short folder: approval paths inside a workspace run to about 185 characters, and Windows refuses paths over
    # 260 unless long paths are enabled (they are not on the RTX host), which fails every hand-off.
    root = Path(tempfile.mkdtemp(prefix='rqb-'))
    try:
        return build_one(code, form, model, folder, calls, root)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def build_one(code, form, model, folder, calls, root):
    from automation_jobs import INTAKE_SOURCE, AutomationJobs, submission
    from resume_dashboard import Workspace
    from resume_bot.automation import CONSENT_VERSION
    from resume_bot.pipeline import CODE, scan
    from resume_bot.storage import write_json

    workspace = Workspace(root, model=model, code_root=code)
    # The queue prepares jobs only while a builder of the same code is alive; this harness is that builder (it
    # builds each hand-off itself, below), as dashboard/check_automation.py does.
    write_json(workspace.inbox / '.resume-bot-health.json', {'last_scan': time.time(), 'code': CODE})
    jobs = AutomationJobs(workspace)
    request = submission({'consent': CONSENT_VERSION, 'role': form['role'], 'candidate': form})
    started = time.monotonic()
    with closing(jobs.connection()) as db, db:
        if REVIEWER.get('source') == 'account':  # as AutomationJobs.enqueue inserts a signed-in candidate's request
            identifier = jobs.insert(db, OWNER, request, per_owner=False)
        else:
            identifier = jobs.insert(db, OWNER, request, INTAKE_SOURCE, form['full_name'], 'benchmark', per_owner=False)
    jobs.start()
    jobs.wake.set()
    reviews, waited = [], 0.0
    deadline = time.monotonic() + 20 * 60
    entry = None
    while time.monotonic() < deadline:
        entry = next(item for item in jobs.list(OWNER) if item['id'] == identifier)
        # The stored status: the list shows a handed-off job as still in progress until the builder finishes it.
        with closing(jobs.connection()) as db:
            stored = db.execute('SELECT status FROM automation WHERE owner=? AND id=?', (OWNER, identifier)).fetchone()[0]
        if stored in DONE:
            # Listed again: the job may have ended between the two reads, and its last notices with it.
            entry = {**next(item for item in jobs.list(OWNER) if item['id'] == identifier), 'status': stored}
            break
        if entry['status'] == 'needs_input':
            asked = time.monotonic()
            reviews.append(review(jobs, identifier, entry))
            waited += time.monotonic() - asked
        time.sleep(0.25)
    prepared = time.monotonic()
    jobs.stop()
    run = {'status': entry['status'] if entry else 'timeout', 'stage': entry and entry.get('stage'),
           'error': entry and entry.get('error'), 'reviews': reviews,
           'notice': entry and entry.get('notice'), 'execution': entry and entry.get('execution')}
    preparation_calls = len(calls)
    build = 0.0
    if run['status'] == 'handed_off':
        import faulthandler
        before = time.monotonic()
        with open(folder / 'build-stacks.txt', 'w', encoding='utf-8') as stacks:
            faulthandler.dump_traceback_later(120, repeat=True, file=stacks)  # where a slow build waits
            try:
                scan(workspace.inbox, workspace.output, once=True, automate=True, overleaf=False)
            finally:
                faulthandler.cancel_dump_traceback_later()
        build = time.monotonic() - before
        # Why a build was refused: the card only says that it was.
        state = workspace.inbox / '.resume-bot-state.json'
        records = json.loads(state.read_text(encoding='utf-8')) if state.is_file() else {}
        run['build_error'] = [record['error_detail'] for record in records.values()
                              if isinstance(record, dict) and record.get('error_detail')]
        entry = next(item for item in jobs.list(OWNER) if item['id'] == identifier)
        run.update(status=entry['status'], stage=entry.get('stage'), error=entry.get('error'),
                   execution=entry.get('execution'))
    run['seconds'] = {'preparation': round(prepared - started - waited, 1), 'build': round(build, 1),
                      'total': round(prepared - started - waited + build, 1)}
    run['ollama_split'] = {'preparation_requests': preparation_calls, 'build_requests': len(calls) - preparation_calls}
    pdfs = sorted(root.rglob('resume.pdf'), key=lambda path: path.stat().st_mtime)
    # Without the Overleaf upload the dashboard reports "Verified outputs are missing" (it expects overleaf.pdf too);
    # the local PDF the builder verified is what is measured here.
    run['built'] = bool(pdfs)
    if pdfs:
        shutil.copyfile(pdfs[-1], folder / 'resume.pdf')
        for name in ('result.json', 'main.tex'):
            if (pdfs[-1].parent / name).is_file():
                shutil.copyfile(pdfs[-1].parent / name, folder / name)
        text = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', str(folder / 'resume.pdf'), '-'],
                              capture_output=True, check=False).stdout.decode('utf-8', 'replace')
        (folder / 'resume.txt').write_text(text, encoding='utf-8')
        run['pages'] = text.count('\f') or 1
    approvals = sorted(root.rglob('approvals/**/*.json'), key=lambda path: path.stat().st_mtime)
    if approvals:
        shutil.copyfile(approvals[-1], folder / 'approval.json')
    return run


LEADING = re.compile(r'\b(led|lead|leading|mentor\w*|coach\w*|managed (?:a|the) team|spearhead\w*|architected|'
                     r'owned|supervis\w*|guided|trained (?:junior|new|team))\b', re.I)
INVENTED = re.compile(r'\d+(?:\.\d+)?\s*%|\b\d+\s*x\b|\b\d{2,}(?:,\d{3})*\+?\s+(?!years?\b)[a-z]', re.I)


def truth_verdict(line, truth, themes):
    """Why a fictional person with this ground truth would not confirm a drafted line, or '' when they would: every
    technology it names is one they used, it claims no number they never gave, and it claims no leadership the truth
    does not hold (``themes``: the themes of the job or project the line is for)."""
    from resume_bot.generate import tools_outside
    # Named tools only: a practice ("Data Validation", "Data Warehousing") is work, judged by the themes, not a tool.
    foreign = tools_outside(line, truth['tools'])
    if foreign:
        return 'tools the person never used: ' + ', '.join(foreign)
    if INVENTED.search(line):
        return 'a number the person never gave'
    if LEADING.search(line) and not {'mentoring', 'review', 'incident'} & set(themes):
        return 'leadership the person never had'
    return ''


def truth_themes(truth, question):
    """The truth themes of the job or project a question is about (from its label), or every theme."""
    label = (question.get('label') or '').casefold()
    for name, project in (truth.get('projects') or {}).items():
        if name.casefold() in label:
            return project['themes']
    for job in truth.get('jobs') or []:
        if job['position'].casefold() in label:
            return job['themes']
    return sorted({t for j in truth.get('jobs') or [] for t in j['themes']} |
                  {t for p in (truth.get('projects') or {}).values() for t in p['themes']})


def person_used(fact, used, lines, leads):
    """What the person answers when the card asks about ``fact`` by name: yes only to what they used or wrote themselves.
    A name neither catalogue knows is a no (a first run said yes to "AWS CLI", which claim_judge reads as AWS)."""
    from resume_bot.claims import _stated
    if fact.startswith('leading'):
        return leads
    return not fact.startswith('doing this') and not claim_judge.claims(fact, used, '\n'.join(lines)) \
        and _stated(fact, '\n'.join([*used, *lines]))


def person_place(question, truth):
    """The job or project of it_roles_unseen's truth a question is about: the tools used there and the true lines."""
    index = question.get('entry')
    if index is None:
        match = re.match(r'(?:experience|projects)\.(\d+)\.', question['id'])
        index = int(match.group(1)) if match else 0
    places = truth['jobs'] if question['field'] == 'bullets' else list(truth['projects'].values())
    place = places[index]
    did = place.get('did') or []
    if did and question['field'] != 'bullets':
        did = [*did, list(truth['projects'])[index]]  # its name says what it is about: "Plant Care Diary"
    return place['tools'], place.get('lines') or place.get('details') or [], did


def review(jobs, identifier, entry):
    """Answer a review. honest: keep only the candidate's own values (no suggestion ticked, no AI draft line kept),
    skip every suggested project, tick no recommended certification. confirm: also keep every drafted work line and
    project detail, ticked suggestions included (a fictional candidate who did that work); projects, skills and
    certifications as honest. truth: the fictional person of tests/fixtures/it_roles_truth/truth answers: a drafted
    line or detail is kept only when it is true for them (truth_verdict), a suggested skill is ticked (and the
    skills confirmed) only when they used it, suggested projects are skipped (they never built them). person: the same
    person, judged by claim_judge.py with the truth of that very job or project (it_roles_unseen). Where the truth lists all
    the work done there (``did``, it_roles_unseen4) a line about other work or another subject is refused too, and a detail
    offered for a short line is ticked only when that list says it.
    truth and person also answer the card's own question about the facts a suggestion adds (``suggestion_facts``):
    they confirm the true ones by name, and tick a line that names a false one only when it is true without that tool
    (the card prints the line without a tool left unconfirmed).
    The readings of the candidate's short notes (``note_readings``): honest keeps what prints without an answer; truth, person
    and confirm choose the first reading of a note to choose that claim_judge finds nothing false in, and keep their own
    words where a reading used without asking says something false (the truth lists what was done, not by which verb)."""
    questions = entry.get('questions') or []
    note_readings = entry.get('note_readings') or []
    mode = REVIEWER['mode']
    truth = REVIEWER.get('truth')
    verdicts, facts_confirmed, details_confirmed = [], {}, {}

    def judged(question, line, claims, true):
        """Why ``line`` is not ticked ('' when it is): ``claims(line)`` says what is false in it, ``true(fact)`` whether
        a fact the card names is true. True named facts are confirmed."""
        offered = question.get('suggestions') or []
        facts = (question.get('suggestion_facts') or [[]] * len(offered))[offered.index(line)] if line in offered else []
        wrong = [fact for fact in facts if not true(fact)]
        why = claims(line) or ('facts the card names that are not true: ' + ', '.join(wrong) if wrong else '')
        if why and wrong and set(wrong) <= set(question.get('confirm_facts') or []):
            from resume_bot.claims import without_tools
            shorter = without_tools(line, wrong)
            if shorter and not claims(shorter):
                why = ''
        if not why:
            confirmed = facts_confirmed.setdefault(question['id'], [])
            confirmed.extend(fact for fact in facts if fact not in wrong and fact not in confirmed)
        return why

    def answer(question):
        value = question.get('value', '') or ''
        field = question.get('field')
        if mode == 'person' and field in ('bullets', 'project_details'):
            used, lines, did = person_place(question, truth)
            if did:
                lines = [*lines, *did]
            told = '\n'.join([*lines, *used, truth['role']])
            leads = any(claim_judge.LEADING.search(line) for line in lines)
            own, kept = REVIEWER.get('own') or '', []
            for line in [*value.splitlines(), *(question.get('suggestions') or [])]:
                line = line.strip()
                if not line or line in kept:
                    continue
                why = '' if line in own else judged(
                    question, line, lambda text: '; '.join([*claim_judge.claims(text, used, '\n'.join(lines), leads),
                                                            *(claim_judge.other_work(text, told) if did else [])]),
                    lambda fact: person_used(fact, used, lines, leads))
                verdicts.append({'question': question['id'], 'line': line, 'own': line in own, 'refused': why})
                if not why:
                    kept.append(line)
            for position, item in enumerate(question.get('line_details') or []):
                ticked = [detail for detail in item['details'] if did and claim_judge.detail_done(detail, lines, used)
                          and not (item.get('suggested') and (claim_judge.unsupported_names(item['line'], used, told)
                                                              or claim_judge.other_work(item['line'], told)))][:3]
                verdicts.append({'question': question['id'], 'completes': item['line'], 'usual': bool(item.get('suggested')),
                                 'details': item['details'], 'ticked': ticked})
                if ticked:
                    details_confirmed.setdefault(question['id'], {})[str(position)] = ticked
            return '\n'.join(kept)
        if mode == 'person' and field == 'skills':
            used = {item.casefold() for item in truth['tools']}
            typed = [item.strip() for item in value.split(',') if item.strip()]
            have = {item.casefold() for item in typed}
            true = lambda item: item.casefold() in used or bool(  # noqa: E731
                claim_judge.names(item) and not claim_judge.unsupported_names(item, truth['tools']))
            ticked = [item for item in question.get('suggestions') or [] if item.casefold() not in have and true(item)]
            verdicts.extend({'question': question['id'], 'skill': item, 'ticked': item in ticked}
                            for item in question.get('suggestions') or [])
            return ', '.join([*typed, *ticked])
        if mode == 'confirm' and field in ('bullets', 'project_details'):
            lines = [line for line in value.splitlines() if line.strip()]
            lines += [line for line in question.get('suggestions') or [] if line not in lines]
            return '\n'.join(lines)
        if mode == 'truth' and truth and field in ('bullets', 'project_details'):
            own = REVIEWER.get('own') or ''
            themes = truth_themes(truth, question)
            kept = []
            for line in [*value.splitlines(), *(question.get('suggestions') or [])]:
                line = line.strip()
                if not line or line in kept:
                    continue
                from resume_bot.generate import tool_stated
                why = '' if line in own else judged(
                    question, line, lambda text: truth_verdict(text, truth, themes),
                    lambda fact: bool({'mentoring', 'review', 'incident'} & set(themes)) if fact.startswith('leading')
                    else not fact.startswith('doing this') and tool_stated(fact, truth['tools']))
                verdicts.append({'question': question['id'], 'line': line, 'own': line in own, 'refused': why})
                if not why:
                    kept.append(line)
            return '\n'.join(kept)
        if mode == 'truth' and truth and field == 'skills':
            from resume_bot.workflow import matched_terms
            used = ' , '.join(truth['tools'])
            typed = [item.strip() for item in value.split(',') if item.strip()]
            have = {item.casefold() for item in typed}
            ticked = [item for item in question.get('suggestions') or []
                      if item.casefold() not in have and matched_terms([item], used)]
            verdicts.extend({'question': question['id'], 'skill': item, 'ticked': item in ticked}
                            for item in question.get('suggestions') or [])
            return ', '.join([*typed, *ticked])
        return value

    answers = {question['id']: answer(question) for question in questions}
    readings_chosen = {}
    if mode in ('truth', 'person', 'confirm'):
        for item in note_readings:
            false = lambda text: []  # noqa: E731
            if truth:
                place = next((job for job in truth['jobs'] if job.get('position') == item.get('place')), None) or \
                    (truth.get('projects') or {}).get(item.get('place'))
                if place:
                    used, lines = place['tools'], place.get('lines') or place.get('details') or []
                    told = '\n'.join([*lines, *(place.get('did') or []), *used, truth['role'], item.get('place') or ''])
                    leads = any(claim_judge.LEADING.search(line) for line in lines)
                    false = lambda text, used=used, lines=lines, told=told, leads=leads: [  # noqa: E731
                        *claim_judge.claims(text, used, '\n'.join(lines), leads),
                        *(claim_judge.other_work(text, told) if place.get('did') else [])]
            if item.get('use'):
                why = false(item['use'])
                verdicts.append({'reading': item['note'], 'used': item['use'], 'refused': '; '.join(why)})
                if why:
                    readings_chosen[item['note']] = ''
                continue
            pick = next((text for text in item.get('readings') or [] if not false(text)), '')
            verdicts.append({'reading': item['note'], 'offered': item.get('readings'), 'chosen': pick})
            if pick:
                readings_chosen[item['note']] = pick
    proposals = entry.get('proposals') or []
    decisions = [{'include': False} for _ in proposals] if proposals else None
    record = {'questions': [{k: q.get(k) for k in ('id', 'field', 'label', 'value')} |
                            {'suggestions': len(q.get('suggestions') or [])} for q in questions],
              'proposals': len(proposals), 'answers': answers,
              'note_readings': note_readings, 'readings_chosen': readings_chosen,
              # Every draft offered, as offered: the drafted work lines and project details (in the box or as
              # suggestions), skill suggestions and the suggested projects.
              'offered': {'questions': [{k: q.get(k) for k in ('id', 'field', 'label', 'value', 'suggestions',
                                                               'suggestion_facts', 'confirm_facts', 'line_details')}
                                        for q in questions],
                          'proposals': proposals}}
    if mode in ('truth', 'person'):
        record['verdicts'] = verdicts
        facts_confirmed = {key: facts for key, facts in facts_confirmed.items() if facts}
        record['facts_confirmed'] = facts_confirmed
        record['details_confirmed'] = details_confirmed
    confirmed = mode in ('truth', 'person') and any(v.get('ticked') for v in verdicts if 'skill' in v)
    try:
        if questions or note_readings:
            jobs.answer(OWNER, identifier, answers, decisions, skills_confirmed=confirmed,
                        **({'facts_confirmed': facts_confirmed} if facts_confirmed else {}),
                        **({'details_confirmed': details_confirmed} if details_confirmed else {}),
                        **({'readings_chosen': readings_chosen} if readings_chosen else {}))
        else:
            jobs.decide_projects(OWNER, identifier, decisions or [])
        record['result'] = 'answered'
    except Exception as error:  # noqa: BLE001
        record['result'] = f'{type(error).__name__}: {error}'
        raise
    return record

if __name__ == '__main__':
    main()
