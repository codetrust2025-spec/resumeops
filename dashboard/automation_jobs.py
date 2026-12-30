"""Durable, owner-scoped one-submit preparation before the existing watcher takes over."""
import base64
import binascii
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import sqlite3
import stat
import time
from collections import Counter
from contextlib import closing, contextmanager, nullcontext
from pathlib import Path
from threading import Event, Lock, Thread


DOCUMENT_LIMIT = 12 * 1024 * 1024
REQUEST_LIMIT = DOCUMENT_LIMIT * 4 // 3 + 65536
RETRY_LIMIT = 8
# Public candidate intake (dashboard/intake.py) has its own capacity: its submissions never make an account's own
# submission wait or fail, and a burst of candidates is saved rather than refused.
INTAKE_SOURCE = 'intake'
INTAKE_PENDING_LIMIT = int(os.environ.get('RESUMEOPS_INTAKE_PENDING_LIMIT', '500'))
# Applications waiting at once from one network (a hashed address). A campus drive behind one address fits; a flood
# from one address stops here instead of filling the GPU queue.
INTAKE_CLIENT_LIMIT = int(os.environ.get('RESUMEOPS_INTAKE_CLIENT_LIMIT', '200'))
QUEUE_PAUSED = '.resumeops-queue-paused'  # operator switch: while present, no new preparation starts
DELETE_ONE_PHRASE = 'DELETE'
DELETE_ALL_PHRASE = 'DELETE ALL'
CANCEL_PHRASE = 'CANCEL'
# A job can be cancelled until it is handed to the resume builder (another process, which finishes it in moments).
CANCELLABLE = ('queued', 'processing', 'retrying', 'needs_input')
# A stopped job that still has its preparation can continue on the default model (continue_on_default).
CONTINUABLE = ('blocked', 'retrying')
TOO_SLOW_STAGE = 'Model too slow on this computer'
# Tokens of AI output one resume needs, for the time a stopped model would have taken: 1,200-2,300 in the runs of
# one application on six models (22 Dec 2026).
RESUME_OUTPUT_TOKENS = 2000
PROTECTED_RECORDS = '.resumeops-protected.json'  # operator-managed: {"records": ["<64 hex id>", ...]}
BUILDER_LOCK = '.resume-bot-watch.sqlite3'  # the watcher holds it on the private inbox for each scan
RETRY_DIR = '.resume-bot-retry'
TRASH = '.deleting-'


def writing_time(rate):
    """How long a resume's AI writing takes at ``rate`` tokens a second, as a sentence; '' when the model sent
    nothing."""
    if not rate:
        return ''
    seconds = RESUME_OUTPUT_TOKENS / rate
    minutes = max(1, round(seconds / 60))
    took = f'{minutes} minute{"s" if minutes != 1 else ""}' if minutes < 120 else f'{round(seconds / 3600)} hours'
    return f" At that speed a resume's AI writing would take about {took}."


class AutomationCapacity(ValueError):
    pass


class CancelRefused(ValueError):
    """This job cannot be cancelled by this request; nothing changed."""
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


class DeleteRefused(ValueError):
    """This record cannot be deleted by this request; nothing changed."""
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


class DeleteBusy(RuntimeError):
    """The resume builder is working on a resume; nothing changed."""


class DeleteFailed(RuntimeError):
    """A file or record could not be deleted; everything was put back and nothing changed."""


def protected_records(root):
    """Record ids that are never deleted. An unreadable list stops every deletion (fail closed)."""
    path = Path(root) / PROTECTED_RECORDS
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return frozenset()
    except (OSError, ValueError) as error:
        raise DeleteFailed('Deletion is unavailable: the protected-records list is unreadable. '
                           'Nothing was deleted.') from error
    records = data.get('records') if isinstance(data, dict) else None
    if not isinstance(records, list) or not all(isinstance(r, str) and re.fullmatch(r'[0-9a-f]{64}', r) for r in records):
        raise DeleteFailed('Deletion is unavailable: the protected-records list is invalid. Nothing was deleted.')
    return frozenset(records)


@contextmanager
def builder_paused(private_inbox, wait):
    """Hold the watcher's private-inbox lock: no build runs and the builder state cannot change meanwhile.
    The watcher waits at most 5 s for this lock, so it is held only for the short rename-and-commit step."""
    if not Path(private_inbox).is_dir():
        yield
        return
    connection = sqlite3.connect(Path(private_inbox) / BUILDER_LOCK, timeout=wait)
    try:
        try:
            connection.execute('BEGIN EXCLUSIVE')
        except sqlite3.OperationalError as error:
            raise DeleteBusy('ResumeOps is building a resume right now. Nothing was deleted; '
                             'try again in a minute.') from error
        yield
    finally:
        connection.close()


def _read_state(path):
    try:
        state = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise DeleteFailed('The resume builder state could not be read. Nothing was deleted; try again.') from error
    if not isinstance(state, dict):
        raise DeleteFailed('The resume builder state is invalid. Nothing was deleted.')
    return state


def _linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))


def _plain_entries(folder):
    """Directory entries that are not links or junctions; nothing if the folder is missing."""
    try:
        with os.scandir(folder) as entries:
            return [entry for entry in entries if not _linked(entry.stat(follow_symlinks=False))]
    except (FileNotFoundError, NotADirectoryError):
        return []


def _no_links(path):
    """Refuse to delete through a link or junction: it could point at shared files or backups."""
    pending = [Path(path)]
    while pending:
        current = pending.pop()
        info = os.lstat(current)
        if _linked(info):
            raise DeleteFailed('A linked folder was found where resume files belong. Nothing was deleted; '
                               'contact the ResumeOps operator.')
        if stat.S_ISDIR(info.st_mode):
            with os.scandir(current) as entries:
                pending.extend(Path(entry.path) for entry in entries)


def _same(path):
    if not path:
        return None
    try:
        return os.path.normcase(str(Path(path).resolve()))
    except OSError:
        return None


def _audit_source(folder):
    """The build request a published folder came from (its audit names it)."""
    try:
        source = json.loads((Path(folder) / 'audit.json').read_text(encoding='utf-8')).get('source')
    except (OSError, ValueError, AttributeError):
        return None
    return Path(source).name if isinstance(source, str) and source else None


def _rename(source, destination, attempts=10):
    for attempt in range(attempts):
        try:
            os.rename(source, destination)
            return
        except PermissionError:  # Windows: a scanner or reader briefly has it open
            if attempt == attempts - 1:
                raise
            time.sleep(0.05)


def _restore(moved):
    """Put every moved path back. One that cannot go back is never swept: its holding folder is renamed
    .undeleted-<token> for the operator to restore, and the error is logged."""
    stuck = set()
    for original, destination in reversed(moved):
        try:
            _rename(destination, original)
        except OSError:
            logging.getLogger('resumeops.automation').exception('Could not put back %s', original)
            stuck.add(destination.parent)
    for holding in stuck:
        try:
            os.rename(holding, holding.with_name(holding.name.replace(TRASH, '.undeleted-', 1)))
        except OSError:
            logging.getLogger('resumeops.automation').exception('Could not protect %s', holding)


def _writable_retry(function, path, _error):
    os.chmod(path, stat.S_IWRITE)
    function(path)


def _remove_tree(path):
    try:
        shutil.rmtree(path, onexc=_writable_retry)
    except OSError:
        pass  # still open somewhere: retried on the next deletion; nothing in it is reachable


def _typed_beside_documents(candidate, role):
    """Details typed in the form beside uploaded documents: every field is optional (the documents may state it)
    and is checked now, so a mistake is reported on submit. Typed values are the candidate's own statements and are
    attested as on the form-only path; a typed name, phone or email replaces what the documents say. A note is read
    with the documents. Nothing typed gives the same request as documents alone."""
    from resume_bot.automation import attested_profile

    if not isinstance(candidate, dict):
        raise ValueError('Expected candidate form details.')
    identity = {}
    for key in ('full_name', 'phone', 'email'):
        value = candidate.get(key) or ''
        if not isinstance(value, str):
            raise ValueError('Expected candidate form details.')
        if value.strip():
            identity[key] = value.strip()
    if len(identity.get('full_name', '')) > 250:
        raise ValueError('Enter the full name.')
    if 'phone' in identity and not 7 <= len(re.sub(r'\D', '', identity['phone'])) <= 15:
        raise ValueError('Enter a valid phone number.')
    if 'email' in identity and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', identity['email']):
        raise ValueError('Enter a valid email address if supplied.')
    background = candidate.get('background') or ''
    if not isinstance(background, str) or len(background) > 7500:
        raise ValueError('Work or education facts must be under 7500 characters.')
    # Stand-ins only let the form check run when the documents supply the name or phone; they are never kept.
    typed = attested_profile({**candidate, 'role': role, 'full_name': identity.get('full_name', 'Stand In'),
                              'phone': identity.get('phone', '+91 90000 00000'), 'email': identity.get('email', '')},
                             entries_required=False)
    extra = {key: value for key, value in typed.items() if key not in ('full_name', 'phone', 'email') and value}
    request = {}
    if identity:
        request['identity'] = {key: typed[key] for key in identity}
    if extra:
        request['attested'] = extra
    if background.strip():
        request['background'] = background.strip()
    if candidate.get('years_of_experience') is not None:
        request['years'] = candidate['years_of_experience']
    return request


def submission(payload):
    from resume_bot.automation import CONSENT_VERSION, attested_profile, select_target

    if not isinstance(payload, dict) or set(payload) - {'consent', 'role', 'candidate', 'document', 'extension', 'documents'}:
        raise ValueError('Expected candidate facts or evidence documents, a target role, and consent.')
    if payload.get('consent') != CONSENT_VERSION:
        raise ValueError('Confirm the facts and consent to publishing the resume on Overleaf.')
    role = select_target(payload.get('role'))
    candidate, document = payload.get('candidate'), payload.get('document')
    if 'documents' in payload:
        if document is not None or payload.get('extension'):
            raise ValueError('Submit candidate documents or a candidate form.')
        documents = payload['documents']
        if not isinstance(documents, list) or not 1 <= len(documents) <= 10:
            raise ValueError('Choose between 1 and 10 candidate documents.')
        normalized, total = [], 0
        for item in documents:
            if not isinstance(item, dict) or set(item) != {'extension', 'document'}:
                raise ValueError('Invalid candidate document.')
            accepted = submission({'consent': payload['consent'], 'role': role, **item})
            total += len(base64.b64decode(accepted['document']))
            if total > DOCUMENT_LIMIT:
                raise ValueError('Candidate documents must total 12 MB or less.')
            normalized.append({'extension': accepted['extension'], 'document': accepted['document']})
        request = {'consent': payload['consent'], 'role': role, 'documents': normalized}
        if candidate is not None:
            request.update(_typed_beside_documents(candidate, role))
        return request
    if (candidate is None) == (document is None):
        raise ValueError('Submit a candidate form or one candidate evidence document.')
    if candidate is not None:
        if not isinstance(candidate, dict) or payload.get('extension'):
            raise ValueError('Expected candidate form details.')
        candidate = {**candidate, 'role': role}
        # Every candidate form: name and phone are mandatory; email is optional but must be valid if given.
        name, phone = candidate.get('full_name'), candidate.get('phone')
        email = candidate.get('email') or ''
        if not isinstance(name, str) or not name.strip() or len(name) > 250:
            raise ValueError('Enter the full name.')
        if not isinstance(phone, str) or not 7 <= len(re.sub(r'\D', '', phone)) <= 15:
            raise ValueError('Enter a valid phone number.')
        if not isinstance(email, str) or (email and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email)):
            raise ValueError('Enter a valid email address if supplied.')
        background = candidate.get('background') or ''
        if not isinstance(background, str) or len(background) > 7500:
            raise ValueError('Work or education facts must be under 7500 characters.')
        # Every typed field, attested as on the form-only path (the note itself is read by the extraction).
        typed = attested_profile(candidate, entries_required=False)
        years = candidate.get('years_of_experience')
        if (candidate.get('work_experience') or candidate.get('education')) and not background.strip():
            return {'consent': CONSENT_VERSION, 'role': role, 'profile': typed, 'years': years}
        # A note is read by the extraction, and the typed fields travel beside it so neither is dropped
        # (merge_attested joins them). Earlier, a note discarded every optional field when no entry was
        # typed, and a typed entry discarded the note.
        request = {'consent': CONSENT_VERSION, 'role': role,
                   'identity': {'full_name': name.strip(), 'phone': phone.strip(), 'email': email.strip()},
                   'background': background.strip()}
        extra = {key: value for key, value in typed.items() if key not in ('full_name', 'phone', 'email') and value}
        if extra:
            request['attested'] = extra
        if years is not None:
            request['years'] = years
        return request
    if payload.get('extension') not in ('pdf', 'docx', 'txt', 'jpg', 'jpeg', 'png') or not isinstance(document, str):
        raise ValueError('Choose PDF, DOCX, TXT, JPG or PNG documents.')
    try:
        raw = base64.b64decode(document, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError('Could not read the uploaded file.') from error
    if not 0 < len(raw) <= DOCUMENT_LIMIT:
        raise ValueError('Choose a candidate evidence document up to 12 MB.')
    return {'consent': CONSENT_VERSION, 'role': role, 'extension': payload['extension'],
            'document': base64.b64encode(raw).decode('ascii')}


# A project with fewer points than this is offered AI-suggested details to tick (projects.N.details).
PROJECT_THIN = 3


def final_objective(profile, shown, sources, record, label, years, how, emphasis=None):
    """(profile, how) with the Career Objective the watcher will accept of the lines the resume prints (``shown``, the approval's
    facts): it was written before the wording step, from the candidate's notes. One that no longer holds, or the role-wide one
    used when the model's sentences failed, is told again from the printed lines where they tell it (resume_bot.objective.choose,
    no model request), under the same final fact check; else the role-wide one."""
    from resume_bot import factcheck
    from resume_bot.objective import accepted, choose, role_wide
    from resume_bot.profile import validate_profile
    evidence = validate_profile(shown)
    summary = profile.get('summary') or ''
    if how != 'composed' and summary and accepted(summary, evidence, label, years):
        return profile, how
    told, _ = choose({}, evidence, label, years)
    if told:
        trial = {**profile, 'summary': told}
        try:
            factcheck.seal(trial, sources, record, label)
            return trial, 'facts'
        except factcheck.Unconfirmed:
            pass
    if summary and accepted(summary, evidence, label, years):
        return profile, how
    return {**profile, 'summary': role_wide(evidence, label, years, emphasis)}, 'composed'


def with_readings(profile, read):
    """A copy of ``profile`` with its work lines and project points told by their readings (``read``: {note: reading})."""
    from resume_bot.ai_sections import join_project, split_project
    from resume_bot.readings import applied
    if not read:
        return profile
    profile = json.loads(json.dumps(profile))
    for entry in profile.get('experience') or []:
        entry['bullets'] = applied(entry['bullets'], read)
    profile['projects'] = [join_project(name, stack, applied(points, read)) if stack or points else name
                           for name, stack, points in map(split_project, profile.get('projects') or [])]
    return profile


class AutomationJobs:
    def __init__(self, workspace):
        self.workspace = workspace
        self.path = workspace.root / '.resumeops-automation.sqlite3'
        self.worker_path = workspace.root / '.resumeops-automation-worker.sqlite3'
        self.wake = Event()
        self.stopping = Event()
        self.lock = Lock()
        self.delete_lock = Lock()
        self.running = {}  # (owner, id): the cancel signal of the job being prepared
        self.thread = None
        with closing(self.connection()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS automation (
                owner TEXT NOT NULL, id TEXT NOT NULL, payload TEXT, checkpoints TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'queued', stage TEXT NOT NULL DEFAULT 'Submission saved',
                percent INTEGER NOT NULL DEFAULT 5, created REAL NOT NULL, updated REAL NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0, next_retry REAL NOT NULL DEFAULT 0,
                job TEXT, error TEXT, PRIMARY KEY(owner,id))''')
            # Notices: entries omitted because the source does not support them. Added in place;
            # earlier releases select columns by name, so rollback is unaffected.
            columns = {row[1] for row in db.execute('PRAGMA table_info(automation)')}
            # role/candidate: History labels. facts: the verified facts of a finished resume, owner-scoped,
            # so it can be regenerated for another role without uploading again. (A hidden_at column left by
            # the earlier soft-delete release is no longer read: deletion is permanent, see delete().)
            # origin: the candidate's own work lines (from documents, the form or typed answers), as opposed to AI
            # drafts, so a role resume never presents drafted target-role work as employment.
            # source: 'intake' for public candidate submissions, NULL for an account's own (see enqueue).
            # client: a hashed network tag of a public submission, for the per-network limit and fair order.
            for column in ('notice', 'role', 'candidate', 'facts', 'origin', 'source', 'client', 'execution', 'ai_model'):
                if column not in columns:
                    db.execute(f'ALTER TABLE automation ADD COLUMN {column} TEXT')
            # Who deleted or cancelled what, and when: one row per Delete or Delete all request and per cancelled
            # job, kept when the resumes go (it holds no resume content: the account key, the resume identifier,
            # counts and the requesting client).
            db.execute('''CREATE TABLE IF NOT EXISTS audit (
                at REAL NOT NULL, owner TEXT NOT NULL, action TEXT NOT NULL, target TEXT, outcome TEXT NOT NULL,
                deleted INTEGER NOT NULL DEFAULT 0, kept INTEGER NOT NULL DEFAULT 0, client TEXT NOT NULL DEFAULT '{}')''')

    def audit(self, owner, identifier, outcome, client=None, db=None, deleted=0, kept=0, action=None):
        """Record one deletion request (or another ``action``). With ``db`` the row joins that transaction (a deletion
        and its record commit together); without, it is written on its own (refused or failed requests)."""
        row = (time.time(), owner, action or ('delete_all' if identifier is None else 'delete'), identifier, outcome,
               deleted, kept, json.dumps(client or {}, sort_keys=True))
        sql = 'INSERT INTO audit (at, owner, action, target, outcome, deleted, kept, client) VALUES (?,?,?,?,?,?,?,?)'
        if db is not None:
            db.execute(sql, row)
            return
        with closing(self.connection()) as own, own:
            own.execute(sql, row)

    def audit_log(self, owner=None, limit=200):
        """The latest deletion and cancellation records, newest first (one account, or all for the operator)."""
        with closing(self.connection()) as db:
            rows = db.execute('SELECT * FROM audit WHERE ? IS NULL OR owner=? ORDER BY at DESC LIMIT ?',
                              (owner, owner, limit)).fetchall()
        return [{**dict(row), 'client': json.loads(row['client'] or '{}')} for row in rows]

    def connection(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA secure_delete=ON')
        return db

    def enqueue(self, owner, payload):
        from resume_bot.execution import Execution

        execution = Execution()
        execution.start('submission')
        request = submission(payload)
        execution.finish()
        with closing(self.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            identifier = self.insert(db, owner, request, execution=execution)
        self.start()
        self.wake.set()
        return identifier

    @staticmethod
    def request_id(request):
        raw = json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        return hashlib.sha256(raw.encode()).hexdigest(), raw

    @staticmethod
    def _version_id(db, owner, identifier):
        """The job id for a request: its own hash, so the same request is the same job. A cancelled job stays exactly
        as it was cancelled and never runs again, so the same request after it is a new job with its own id."""
        candidate, n = identifier, 0
        while True:
            row = db.execute('SELECT status FROM automation WHERE owner=? AND id=?', (owner, candidate)).fetchone()
            if not row or row['status'] != 'cancelled':
                return candidate
            n += 1
            candidate = hashlib.sha256(f'{identifier}:again:{n}'.encode()).hexdigest()

    def selected_model(self):
        """The model a job submitted now is pinned to (it keeps it through every AI step and retry)."""
        from resume_bot.ollama import OllamaError
        try:
            return self.workspace.model
        except OllamaError:
            return None  # an unreadable preference is reported when the job starts; nothing is substituted

    def insert(self, db, owner, request, source=None, candidate=None, client=None, per_owner=True, identifier=None, execution=None):
        """Save a validated request inside the caller's transaction (``BEGIN IMMEDIATE``); the same request from
        the same owner is the same job (never processed twice). Account submissions keep their limits (four in
        progress per account, 24 waiting overall); intake submissions have their own, larger limit, and at most
        INTAKE_CLIENT_LIMIT of them wait at once from one network (``client``). ``per_owner=False``: the operator
        starting candidates' applications, which the intake limits govern instead of an account's four.
        ``identifier``: the job's own id instead of the request's hash (a new version of an application)."""
        hashed, raw = self.request_id(request)
        identifier = identifier or self._version_id(db, owner, hashed)
        if db.execute('SELECT 1 FROM automation WHERE owner=? AND id=?', (owner, identifier)).fetchone():
            return identifier
        pending = db.execute("SELECT count(*) FROM automation WHERE status in ('queued','processing','retrying') AND owner=?",
                             (owner,)).fetchone()[0] if per_owner else 0
        if source == INTAKE_SOURCE:
            waiting = db.execute("SELECT count(*) FROM automation WHERE payload IS NOT NULL AND source=? AND "
                                 "status<>'cancelled'", (INTAKE_SOURCE,)).fetchone()[0]
            if pending >= 4 or waiting >= INTAKE_PENDING_LIMIT:
                raise AutomationCapacity('Applications are queued to capacity right now. Your form is kept on this '
                                         'device; it is sent again automatically.')
            if client and db.execute("SELECT count(*) FROM automation WHERE source=? AND client=? AND status IN "
                                     "('queued','processing','retrying')", (INTAKE_SOURCE, client)).fetchone()[0] \
                    >= INTAKE_CLIENT_LIMIT:
                raise AutomationCapacity('Many applications from your network are waiting to be prepared. Your form '
                                         'is kept on this device; it is sent again automatically.')
        else:
            global_pending = db.execute('SELECT count(*) FROM automation WHERE payload IS NOT NULL AND source IS NULL '
                                        "AND status<>'cancelled'").fetchone()[0]
            if pending >= 4 or global_pending >= 24:
                raise AutomationCapacity('The automation queue is busy. Try again shortly.')
        now = time.time()
        db.execute('INSERT INTO automation(owner,id,payload,created,updated,role,source,candidate,client,execution,'
                   'ai_model) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                   (owner, identifier, raw, now, now, request['role'], source, candidate, client,
                    json.dumps(execution.events) if execution else None, self.selected_model()))
        return identifier

    # Preparation order: an account's own submissions first, then public intake, each oldest first (a job that
    # waited for the candidate's review keeps its place). Within each, the queue takes turns between networks
    # (accounts): the first waiting job of every network, then the second of every network, and so on, so 200
    # applications from one address never hold back a candidate applying from another.
    ORDER = "ORDER BY (source IS NOT NULL), created"
    FAIR = ("SELECT * FROM (SELECT *, row_number() OVER (PARTITION BY (source IS NOT NULL), COALESCE(client, owner) "
            "ORDER BY created) AS fair_rank FROM automation WHERE {where}) "
            "ORDER BY (source IS NOT NULL), fair_rank, created")

    def paused(self):
        return (self.workspace.root / QUEUE_PAUSED).is_file()

    def set_paused(self, paused):
        flag = self.workspace.root / QUEUE_PAUSED
        if paused:
            flag.write_text(json.dumps({'paused_at': time.time()}), encoding='utf-8')
        else:
            flag.unlink(missing_ok=True)
            self.wake.set()

    def queue_positions(self, db=None):
        """{(owner, id): jobs ahead} for every job waiting to be prepared, in preparation order."""
        with (nullcontext(db) if db is not None else closing(self.connection())) as connection:
            rows = connection.execute(self.FAIR.format(
                where="status IN ('queued','retrying','processing')")).fetchall()
        return {(row['owner'], row['id']): index for index, row in enumerate(rows)}

    def queue_summary(self):
        with closing(self.connection()) as db:
            counts = dict(db.execute('SELECT status, count(*) FROM automation GROUP BY status').fetchall())
            intake = dict(db.execute('SELECT status, count(*) FROM automation WHERE source=? GROUP BY status',
                                     (INTAKE_SOURCE,)).fetchall())
        return {'paused': self.paused(), 'counts': counts, 'intake': intake}

    # The builder's measured stages, placed in the published progress bands: ATS analysis 65-75,
    # LaTeX 75-85, PDF 85-90, Overleaf 90-95, verification 95-99; 100 only after History verifies
    # the downloads (see below).
    WATCHER_BANDS = {'validate': (65, 66), 'job': (66, 67), 'source': (67, 68), 'ai': (68, 68),
                     'checks': (68, 75), 'latex': (75, 85), 'pdf': (85, 90), 'overleaf': (90, 95), 'verify': (95, 99)}

    def _watcher_percent(self, task):
        from resume_bot.progress import BANDS
        key = task.get('stage_key')
        if key not in self.WATCHER_BANDS or key not in BANDS:
            return 65
        low, high = self.WATCHER_BANDS[key]
        _, band_low, band_high, _ = BANDS[key]
        fraction = max(0.0, min(1.0, ((task.get('percent') or band_low) - band_low) / max(1, band_high - band_low)))
        return low + round(fraction * (high - low))

    def _status(self, row, state, owner):
        from resume_bot.execution import BUILD, PREPARATION

        current = dict(row)
        name = current.pop('job')
        prep = json.loads(current.pop('execution', None) or '[]')
        build = state.get(name, {}).get('execution', [])
        events = prep + build
        current['execution'] = events or None
        if events and current['status'] not in ('blocked', 'cancelled'):
            observed = {row['key'] for row in events}
            current['pending_stages'] = [key for key in (*PREPARATION, *BUILD) if key not in observed]
        if not name:
            return current
        task = state.get(name, {})
        if not current.get('ai_model') and task.get('ai_model'):
            current['ai_model'] = task['ai_model']
        state_name = task.get('status')
        current.update(stage=task.get('stage') or 'Waiting for the resume builder',
                       percent=self._watcher_percent(task) if task else 65)
        if state_name == 'ok' and task.get('percent') == 100:
            key = self.workspace.private_revision_key(task.get('output'), owner)
            revision = self.workspace.revision(key) if key else None
            if (revision and revision.get('ats') and revision.get('overleaf')
                    and self.workspace.artifact(key, 'resume.pdf') and self.workspace.artifact(key, 'overleaf.pdf')):
                remote = revision['overleaf']
                url = remote.get('url', '')
                if re.fullmatch(r'https://www\.overleaf\.com/project/[A-Za-z0-9_-]+', url) and remote.get('pdf_sha256'):
                    current.update(status='complete', stage='Verified resume ready', percent=100,
                                   revision=key, ats=revision.get('ats'), overleaf=url)
                    current.pop('pending_stages', None)
                    return current
            current.update(status='blocked', stage='Checking verified outputs', percent=99,
                           error='Verified outputs are missing. Contact the ResumeOps operator.')
            if events:
                current['execution'] = [row for row in events if row['key'] != 'delivery'] + [
                    {'key': 'delivery', 'status': 'failed', 'reason': current['error']}]
            return current
        current['status'] = 'processing'
        if state_name == 'failed':
            if task.get('awaiting_sign_in'):
                current.update(status='blocked', stage='Waiting for Overleaf sign-in', next_retry=0,
                               error=task.get('error'))
            elif task.get('next_retry'):
                current.update(status='retrying', next_retry=task['next_retry'],
                               error=task.get('error'))
            else:
                current.update(status='blocked', error=task.get('error') or 'The watcher needs attention.')
        return current

    def list(self, owner, identity=None):
        fields = ('id, status, stage, percent, attempts, next_retry, error, created, updated, job, notice, role, '
                  'candidate, execution, ai_model')
        with closing(self.connection()) as db:
            rows = db.execute(f"SELECT {fields}, CASE status WHEN 'needs_input' THEN checkpoints END AS waiting, "
                              "facts IS NOT NULL AS regenerable, payload IS NOT NULL AS kept, "
                              "CASE WHEN json_valid(payload) THEN json_extract(payload, '$.edited_from') END AS edited_from "
                              'FROM automation WHERE owner=? AND (? IS NULL OR id=?) ORDER BY created DESC LIMIT 50',
                              (owner, identity, identity)).fetchall()
        state = self.workspace.automation_state()
        ahead = self.queue_positions() if any(row['status'] in ('queued', 'retrying') for row in rows) else {}
        # Nothing is prepared while the resume builder is offline or runs other code (automation_ready); a waiting job
        # says so instead of showing the same place in the queue for days (27 Nov - 2 Dec 2026).
        offline = bool(ahead) and not self.workspace.automation_ready()
        default = self.default_model()
        jobs = []
        for row in rows:
            job = self._status(row, state, owner)
            job['cancellable'] = row['status'] in CANCELLABLE  # the builder's stage also shows as processing
            job.pop('kept', None)
            if self._continuable(row['status'], row['kept'], row['ai_model'], default):
                job['continue_model'] = default
            if row['status'] in ('queued', 'retrying') and (owner, row['id']) in ahead:
                job['queue_ahead'] = ahead[(owner, row['id'])]  # jobs to be prepared before this one
                job['queue_paused'] = self.paused()
                job['builder_offline'] = offline
            job['notice'] = json.loads(job.get('notice') or '[]')
            job['regenerable'] = bool(job.get('regenerable')) and job['status'] == 'complete'
            if not job.get('edited_from'):
                job.pop('edited_from', None)  # only an AI Edit version names the resume it came from
            waiting = json.loads(job.pop('waiting') or '{}')  # only the questions and proposals leave the server
            if job['status'] == 'needs_input':
                from resume_bot.claims import reviewable, with_added_tools
                job['questions'] = [{key: question.get(key) for key in ('id', 'field', 'label', 'explanation', 'value',
                                                                        'drafted', 'suggestions',
                                                                        'suggestion_groups', 'suggestions_legend',
                                                                        'suggestion_facts', 'confirm_facts', 'line_details')}
                                    for question in (reviewable(q, waiting.get('draft'))
                                                     for q in waiting.get('questions', []))]
                job['proposals'] = ([] if (waiting.get('facts') or {}).get('projects') else with_added_tools(
                    waiting.get('proposals', []), waiting.get('draft') or waiting.get('facts')))
                job['certifications'] = waiting.get('certification_options', [])
                job['note_readings'] = waiting.get('note_readings', [])
            jobs.append(job)
        return jobs

    def cancel(self, owner, identifier, client=None):
        """Stop one job: waiting, being prepared, retrying or waiting for its review. Only this job changes, and only
        its state: the submission, the answers and every step already saved stay in its record. It never runs again,
        not even after a restart; the same request sent again is a new job. Cancelling twice is one cancellation.

        The state is saved first, in one transaction, so it holds even if this process stops here. Then the job's AI
        request is disconnected, which frees the model, and the worker goes on to the next job. Every write of the
        worker excludes a cancelled job (_update), so nothing it was still doing can undo this."""
        from resume_bot.execution import Execution

        with closing(self.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT status, execution FROM automation WHERE owner=? AND id=?',
                             (owner, identifier)).fetchone()
            if not row:
                raise CancelRefused('This resume does not exist or was deleted.', 404)
            if row['status'] == 'cancelled':
                return
            if row['status'] not in CANCELLABLE:
                raise CancelRefused('This resume is already with the resume builder or finished, so it can no longer be '
                                    'cancelled. Nothing was changed.', 409)
            execution = Execution(json.loads(row['execution'] or '[]'))
            execution.finish('cancelled', 'Cancelled before this step finished.')
            db.execute("UPDATE automation SET status='cancelled',stage='Cancelled',error=NULL,next_retry=0,updated=?,"
                       'execution=? WHERE owner=? AND id=?',
                       (time.time(), json.dumps(execution.events) if execution.events else None, owner, identifier))
            self.audit(owner, identifier, 'cancelled from ' + row['status'], client, db=db, action='cancel')
        running = self.running.get((owner, identifier))
        if running:
            running.cancel()

    def default_model(self):
        settings = getattr(self.workspace, 'model_settings', None)
        return getattr(settings, 'default', None) or 'qwen2.5:7b'

    @staticmethod
    def _continuable(status, kept, model, default):
        return status in CONTINUABLE and bool(kept) and model not in (None, default)

    def continue_on_default(self, owner, identifier, client=None):
        """Continue one stopped job on the default model: the same job, with its submission, its answers and every
        step already done; only the steps still to do run on the default model, and the record names both models.
        For a job whose model was too slow on this computer (ModelTooSlow) or that needs attention after another
        Ollama problem. Nothing else changes, and no other job: a new job is never made for it."""
        model = self.default_model()
        with closing(self.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT status, ai_model, payload IS NOT NULL AS kept FROM automation '
                             'WHERE owner=? AND id=?', (owner, identifier)).fetchone()
            if not row:
                raise CancelRefused('This resume does not exist or was deleted.', 404)
            if not self._continuable(row['status'], row['kept'], row['ai_model'], model):
                raise CancelRefused(f'Only a stopped job that still has its preparation can continue on {model}. '
                                    'Nothing was changed.', 409)
            db.execute("UPDATE automation SET ai_model=?,status='queued',stage=?,error=NULL,attempts=0,next_retry=0,"
                       'updated=? WHERE owner=? AND id=?',
                       (model, f'Waiting to continue on {model}', time.time(), owner, identifier))
            self.audit(owner, identifier, f'continue on {model} after {row["ai_model"]} ({row["status"]})', client,
                       db=db, action='continue')
        self.wake.set()
        return model

    def _too_slow(self, key, execution, message, rate=None):
        """The job's model was too slow on this computer: stop the job, keep everything, and never retry it on that
        model (the same request would be as slow). It can continue on the default model."""
        from resume_bot.cancellation import Cancelled

        execution.finish('failed', message, publish=False)
        try:
            with closing(self.connection()) as db, db:
                self._update(db, key, "status='blocked',stage=?,error=?,next_retry=0,updated=?,execution=?",
                             (TOO_SLOW_STAGE, f'{message}{writing_time(rate)} Nothing this job had done was lost: '
                              f'it can continue on {self.default_model()}.', time.time(), json.dumps(execution.events)))
        except Cancelled:
            pass  # cancelled meanwhile: it stays cancelled
        logging.getLogger('resumeops.automation').warning('Preparation of %s stopped: %s', key[1][:12], message)

    def _update(self, db, key, assignments, values):
        """A write of the worker to the job it is preparing; Cancelled when that job was cancelled meanwhile (it may
        have been deleted since)."""
        from resume_bot.cancellation import Cancelled

        if not db.execute(f"UPDATE automation SET {assignments} WHERE owner=? AND id=? AND status<>'cancelled'",
                          (*values, *key)).rowcount:
            raise Cancelled()

    # Permanent deletion. One resume (identifier) or every resume of one owner is deleted with everything
    # built from it: the record, the build request, the builder's state entry, every output folder (PDF,
    # LaTeX, Overleaf ZIP and PDF, profile, result, audit), the approval records and any retry marker.
    #
    # Safety rules:
    # - Only the owner's own records; ids of other accounts behave as nonexistent.
    # - Records on the operator's protected list (acceptance reference records) are never deleted.
    # - A record whose preparation is running right now is kept (its files do not exist yet).
    # - Anything another remaining record still uses is kept; nothing outside the owner's private folders
    #   is touched; a link or junction anywhere in a folder stops the whole deletion.
    # - All or nothing: the builder is paused (its own lock), every path is first renamed into a hidden
    #   .deleting-<token> folder on the same volume, then the state entry and the records are deleted in one
    #   transaction. Any failure renames everything back. The hidden folders are then removed; a removal
    #   that fails (an open file) is retried on the next deletion. Nothing in them is reachable any more.
    def delete(self, owner, identifier=None, wait=10, client=None):
        """Permanently delete one resume (``identifier``) or every resume of ``owner``. Every request is recorded
        in the audit table: a deletion together with its record, a refusal or failure on its own."""
        with self.delete_lock:  # one deletion at a time: a sweep never meets another deletion's files
            protected = protected_records(self.workspace.root)
            self.purge_deleted()
            try:
                try:
                    for paused in (self._needs_builder(owner, identifier), True):
                        with builder_paused(self.workspace.private_inbox, wait) if paused else nullcontext():
                            with closing(self.connection()) as db:
                                db.execute('BEGIN IMMEDIATE')
                                try:
                                    result = self._delete(db, owner, identifier, protected, paused, client)
                                except BaseException:
                                    db.rollback()
                                    raise
                        if result is not None:
                            break
                except sqlite3.OperationalError as error:
                    raise DeleteBusy('ResumeOps is busy saving another change. Nothing was deleted; '
                                     'try again in a moment.') from error
                except OSError as error:
                    raise DeleteFailed('Resume files could not be read. Nothing was deleted; try again.') from error
            except (DeleteRefused, DeleteBusy, DeleteFailed) as error:
                outcome = {DeleteRefused: 'refused', DeleteBusy: 'busy'}.get(type(error), 'failed')
                try:
                    self.audit(owner, identifier, f'{outcome}: {error}', client)
                except sqlite3.Error:
                    logging.getLogger('resumeops.automation').exception('Could not record a refused deletion')
                raise
            self.purge_deleted()
            return result

    def _needs_builder(self, owner, identifier):
        """Deleting files the builder may use needs it paused; a record that never reached it does not."""
        if identifier is None:
            return True
        with closing(self.connection()) as db:
            row = db.execute('SELECT job FROM automation WHERE owner=? AND id=?', (owner, identifier)).fetchone()
        return bool(row and row['job'])

    def _delete(self, db, owner, identifier, protected, paused, client=None):
        rows = db.execute('SELECT id, status, job FROM automation WHERE owner=? AND (? IS NULL OR id=?)',
                          (owner, identifier, identifier)).fetchall()
        if identifier is not None:
            if not rows:
                raise DeleteRefused('This resume does not exist or was already deleted.', 404)
            if identifier in protected:
                raise DeleteRefused('This record is protected and cannot be deleted.', 403)
            if rows[0]['status'] == 'processing':
                raise DeleteRefused('This resume is being prepared right now. Delete it when it finishes.', 409)
        kept = [{'id': row['id'], 'reason': 'protected' if row['id'] in protected else 'in_progress'}
                for row in rows if row['id'] in protected or row['status'] == 'processing']
        targets = {row['id']: row['job'] for row in rows if row['id'] not in protected and row['status'] != 'processing'}
        if not paused and (identifier is None or any(targets.values())):
            return None  # it reached the builder meanwhile: start again with the builder paused
        staying = {row['job'] for row in db.execute('SELECT owner, id, job FROM automation WHERE job IS NOT NULL')
                   if not (row['owner'] == owner and row['id'] in targets)}
        state_path = self.workspace.private_inbox / '.resume-bot-state.json'
        state = _read_state(state_path)
        # Delete all also clears this owner's leftovers (older builds, interrupted build folders), but not
        # while one of their resumes is being prepared: that preparation is about to publish its own files.
        sweep = identifier is None and not any(item['reason'] == 'in_progress' for item in kept)
        jobs = {job for job in targets.values() if job and job not in staying}
        paths, drop = self._owned_paths(owner, jobs, state, staying, sweep)
        token = secrets.token_hex(8)
        moved = []
        try:
            for path, _ in paths:
                _no_links(path)  # checked for every path before anything moves
            for path, root in paths:
                holding = root / (TRASH + token)
                holding.mkdir(exist_ok=True)
                destination = holding / str(len(moved))
                _rename(path, destination)
                moved.append((path, destination))
        except (OSError, DeleteFailed) as error:
            _restore(moved)
            if isinstance(error, DeleteFailed):
                raise
            raise DeleteFailed('A file could not be deleted (it may be open). Nothing was deleted; try again.') from error
        from resume_bot.storage import write_json
        try:
            if drop:
                write_json(state_path, {key: value for key, value in state.items() if key not in drop})
            db.executemany('DELETE FROM automation WHERE owner=? AND id=?', ((owner, key) for key in targets))
            self.audit(owner, identifier, 'deleted', client, db=db, deleted=len(targets), kept=len(kept))
            db.commit()
        except Exception as error:
            db.rollback()
            if drop:
                try:
                    write_json(state_path, state)
                except OSError:
                    logging.getLogger('resumeops.automation').exception('Could not restore the builder state')
            _restore(moved)
            raise DeleteFailed('The deletion could not be recorded. Nothing was deleted; try again.') from error
        return {'deleted': len(targets), 'kept': kept}

    def _owned_paths(self, owner, jobs, state, staying, sweep):
        """Every file and folder built for the given jobs of one owner, as (path, same-volume root)."""
        inbox, approvals = self.workspace.private_inbox, self.workspace.approvals
        output_root = self.workspace.private_output
        folder_root = output_root / ('private-' + owner)
        name = re.compile(r'private-' + re.escape(owner) + r'-[0-9a-f]{64}\.json')
        if sweep:
            found = set(jobs) | {key for key in state if name.fullmatch(key)}
            found |= {entry.name for entry in _plain_entries(inbox) if name.fullmatch(entry.name)}
            found |= {entry.name + '.json' for entry in _plain_entries(approvals) if name.fullmatch(entry.name + '.json')}
            jobs = {job for job in found if job not in staying}
        jobs = {job for job in jobs if name.fullmatch(job)}  # never a job of another owner
        keep = {_same(state[key].get('output')) for key in staying if isinstance(state.get(key), dict)} - {None}
        current = {_same(state[key].get('output')) for key in jobs if isinstance(state.get(key), dict)} - {None}
        paths = []
        for job in sorted(jobs):
            for path, root in ((inbox / job, inbox), (inbox / RETRY_DIR / job, inbox),
                               (approvals / job[:-len('.json')], approvals)):
                if os.path.lexists(path):
                    paths.append((path, root))
        for entry in _plain_entries(folder_root):
            folder = Path(entry.path)
            if not entry.is_dir(follow_symlinks=False) or _same(folder) in keep:
                continue
            source = _audit_source(folder)
            if (_same(folder) in current or source in jobs
                    or (sweep and (entry.name.startswith('resume-build-') or (source and source not in staying)))):
                paths.append((folder, output_root))
        return paths, [job for job in jobs if job in state]

    def purge_deleted(self):
        """Remove what deletions moved aside. Their records are already gone; failures retry next time."""
        for root in (self.workspace.private_inbox, self.workspace.approvals, self.workspace.private_output):
            for entry in _plain_entries(root):
                if entry.name.startswith(TRASH) and entry.is_dir(follow_symlinks=False):
                    _remove_tree(entry.path)

    @staticmethod
    def _legacy_origin(facts, notice):
        """For a resume finished before origins were recorded: the work lines of every job whose lines were not
        confirmed from an AI draft (its notices say which were)."""
        notes = json.loads(notice or '[]')
        drafted = lambda job: any(note.startswith('Reviewed and confirmed by you (AI draft): Work as ' + job['position'])
                                  for note in notes)
        return {'bullets': [line for job in facts['experience'] if not drafted(job) for line in job['bullets']]}

    @staticmethod
    def _draft_question(facts, index, lines, label, carry=(), grounded=False, details=(), asked=()):
        """The work question for one job. The box holds exactly the candidate's own lines (or nothing); every AI line
        is an unticked suggestion beside it, with the facts it adds to that job (resume_bot.claims.reviewable), and is
        printed only when ticked. The candidate's lines about another field's work (``carry``) are not shown beside the
        drafts: they stay in the stored facts for other roles and are never printed on this role's resume.
        ``grounded``: a candidate's application, reviewed by the operator on the candidate's behalf.
        ``details``: for the candidate's own short lines, details to tick one by one (resume_bot.detail.as_offered).
        ``asked``: the notes the review's readings group already asks about (resume_bot.readings), never asked twice.

        No line is ever pre-filled. Seen in a benchmark (13 Dec 2026): pre-filled drafts confirmed with one Continue
        printed "Configured EC2 instances with Auto Scaling groups for load balancing" for an intern whose application
        says only "Launched EC2 instances and configured security groups". Applications stopped pre-filling then;
        uploads and typed details did so until 25 Dec 2026."""
        from resume_bot.claims import reviewable
        entry = facts['experience'][index]
        suggested = list(lines or [])
        carry = [line for line in carry if line in (entry.get('bullets') or [])] if suggested else []
        own = [line for line in entry.get('bullets') or [] if line not in carry]
        place = ' at ' + entry['company'] if entry.get('company') else ''
        dates = ' - '.join(value for value in (entry.get('start'), entry.get('end')) if value)
        # A job the documents give only an employer and dates for is named by them (no title is invented).
        title = ('Work as ' + entry['position'] + place if entry.get('position') else
                 'Work' + place + (f' ({dates})' if dates else ''))
        who, whose = ('the candidate', "the candidate's") if grounded else ('you', 'your')
        explanation = ('In your own simple words, what did you do? One line each. Leave it empty to list this job '
                       'without details.')
        if suggested:
            explanation = (f'AI joined {whose} related notes into {label} lines; {whose} own lines are in the box'
                           + f'. Tick only work {who} actually did: an unticked suggestion is never printed.'
                           + (' Lines about other work are kept for other roles.' if carry else ''))
        elif details:
            explanation = (f'{whose[:1].upper()}{whose[1:]} own lines are in the box. Below them, tick the details that are true '
                           'of that work: only ticked details are added.')
        # One optional clarification, inside the existing edit box. Never create a review stop.
        from resume_bot.language import opening_form
        from resume_bot.phrasing import as_work
        asked = {' '.join(str(note).split()) for note in asked}
        unclear = next((line for line in own if 1 <= len(line.split()) <= 9 and not opening_form(as_work(line))
                        and ' '.join(line.split()) not in asked), None)
        if unclear:
            topic = unclear[:80] + ('...' if len(unclear) > 80 else '')
            explanation = f'Optional: what did {who} do for "{topic}", and how? Edit that line above.'
        question = {'id': f'experience.{index}.bullets', 'section': 'experience', 'entry': index, 'field': 'bullets',
                    'drafted': bool(suggested or details), 'value': '\n'.join(own),
                    'label': title + (' (AI draft)' if suggested else ''), 'explanation': explanation}
        if details:
            question['line_details'] = list(details)
        if suggested:
            question['suggestions'] = suggested
            question['suggestions_legend'] = f'AI-drafted lines (tick only work {who} actually did)'
        if carry:
            question['carry'] = carry
        return reviewable(question, facts)

    @classmethod
    def _with_line_details(cls, facts, questions, for_role, label, checkpoints, draft, grounded, target, years):
        """``questions`` of a review with details to tick for the candidate's own short lines (resume_bot.detail), in their
        technical jobs and their projects, and with ordinary work with their own tools (resume_bot.workbank) where a job or
        project that is asked about has too little to choose from. Only added to a review that happens anyway: a resume is
        never stopped for them. ``draft(lines)`` asks the model, once per resume."""
        from resume_bot.detail import as_offered, short_lines
        from resume_bot.generate import split_project, technical_job
        jobs = {} if checkpoints.get('drafts_reviewed') else {
            index: short_lines(for_role(entry)) for index, entry in enumerate(facts['experience']) if technical_job(entry['position'])}
        projects = {} if checkpoints.get('project_details_reviewed') else {
            index: short_lines(split_project(project)[2]) for index, project in enumerate(facts.get('projects') or [])}
        lines = [line for group in (jobs, projects) for own in group.values() for line in own]
        details = checkpoints.get('line_details')
        if details is None:
            details = draft(lines) if lines else {}
        questions, place = list(questions), {(q['field'], q['entry']): q for q in questions}
        for index, own in jobs.items():
            offered = as_offered(details, own)
            if offered and ('bullets', index) in place:
                place['bullets', index].update(line_details=offered, drafted=True)
            elif offered:
                questions.append(cls._draft_question(facts, index, None, label, grounded=grounded, details=offered,
                                                     asked=() if grounded else tuple(checkpoints.get('readings') or {})))
        for index, own in projects.items():
            offered = as_offered(details, own)
            if offered and ('project_details', index) in place:
                place['project_details', index].update(line_details=offered, drafted=True)
            elif offered:
                questions.append({
                    'id': f'projects.{index}.details', 'section': 'projects', 'entry': index, 'field': 'project_details',
                    'drafted': True, 'label': f"Additional details for {split_project(facts['projects'][index])[0]}", 'value': '',
                    'line_details': offered, 'explanation': 'Tick the details that are true of what is already written: only ticked '
                    'details are added. Add any other fact, one per line, or leave the box blank.'})
        cls._with_ordinary_work(facts, questions, for_role, target, years)
        order = {'bullets': 0, 'skills': 1, 'project_details': 2}
        return sorted(questions, key=lambda q: (order.get(q['field'], 1), q['entry'] or 0))

    @staticmethod
    def _role_tools(facts, target):
        """The candidate's own tools that the role uses, its everyday ones (Git, Jira) last."""
        from resume_bot.generate import GENERIC_TOOLS, evidence_tools, role_vocabulary
        from resume_bot.workflow import matched_terms
        vocabulary = role_vocabulary(target)
        mine = [tool for tool in evidence_tools(facts) if matched_terms(vocabulary, tool)]
        return sorted(mine, key=lambda tool: bool(matched_terms(GENERIC_TOOLS, tool)))

    @staticmethod
    def _supported_drafts(lines, notes):
        """The AI ``lines`` the candidate's own ``notes`` about that job or project say (resume_bot.ai_sections.evidence)."""
        from resume_bot.ai_sections import evidence
        return [line for line in lines if evidence(line, notes)]

    @staticmethod
    def _work_from_notes(facts, target, label, years, missing, for_role, model, progress):
        """{job index: lines} for the ``missing`` jobs: what related notes of the same job say together."""
        from resume_bot.ai_sections import draft_joined_lines
        joined = draft_joined_lines({index: for_role(facts['experience'][index]) for index in missing}, label, model, progress)
        return {int(index): lines for index, lines in joined.items()}

    @staticmethod
    def _points_from_notes(facts, projects, label, years, model, progress):
        """{project index: lines} for ``projects`` [(index, project)], from each project's own points."""
        from resume_bot.ai_sections import draft_joined_lines, split_project
        return draft_joined_lines({index: split_project(project)[2] for index, project in projects}, label, model, progress)

    @classmethod
    def _without_guesses(cls, facts, target, label, work):
        """The drafted ``work`` without a line that job's own notes do not say. On 26 unseen people (30 Dec 2026) 75 of 82
        lines drafted from titles and skills told work, tools or subjects the person never had there."""
        return {index: cls._supported_drafts(lines, facts['experience'][index]['bullets']) for index, lines in work.items()}

    @classmethod
    def _with_ordinary_work(cls, facts, questions, for_role, target, years):
        """Adds ordinary work with the candidate's own tools to the job and project ``questions`` that offer too little."""
        from resume_bot.generate import draft_weakness, minimum_lines, split_project, technical_job, told_again
        from resume_bot.workbank import ordinary_work
        tools, told = cls._role_tools(facts, target), []
        for question in questions:
            offered = question.get('suggestions') or []
            if question['field'] == 'bullets':
                entry = facts['experience'][question['entry']]
                if not technical_job(entry['position']):
                    continue
                own, mine = for_role(entry), tools
                needed = max(3, minimum_lines(question['entry'], entry['position'], years))
            elif question['field'] == 'project_details':
                _, mine, own = split_project(facts['projects'][question['entry']])
                offered, needed = [line for line in offered if not draft_weakness(line)], 3
            else:
                continue
            # One more than it lacks, and never none while the candidate's own lines are too few: a model's lines are guesses,
            # and a job whose guesses are all untrue would be left empty.
            lacking = max(needed + 1 - len(own) - len(offered), min(3, needed - len(own)))
            start = 2 * (question['entry'] or 0)
            more = ordinary_work(mine, [*own, *(question.get('suggestions') or []), *told], lacking, start) if lacking > 0 else []
            if len(more) < lacking:
                # A tool only a model's line names may be asked about too: that line is a guess the candidate may leave out.
                asked = [item['line'] for item in more]
                more += ordinary_work(mine, [*own, *asked, *told], lacking - len(more), start)
            # One piece of work is asked about once: usual work comes with details to tick, a model's line about it does not.
            more = [item for item in more if not told_again(item['line'], own)]
            usual = [item['line'] for item in more]
            keep = [index for index, line in enumerate(question.get('suggestions') or []) if not told_again(line, usual)]
            for key in ('suggestions', 'suggestion_facts'):  # one list of added facts per suggestion: they go together
                if len(keep) < len(question.get(key) or []):
                    question[key] = [question[key][index] for index in keep]
            if question.get('confirm_facts'):  # nor is a fact asked about that no line left on the card adds
                question['confirm_facts'] = [fact for fact in question['confirm_facts']
                                             if any(fact in facts_ for facts_ in question.get('suggestion_facts') or [])]
            if more:
                question['line_details'] = [*question.get('line_details', []), *({**item, 'suggested': True} for item in more)]
                told += [item['line'] for item in more]

    @staticmethod
    def _project_choices(checkpoints, notes, decisions):
        """Apply the candidate's decision on each suggested project. Only projects they confirm, as they
        edited them, become resume content; the rest are dropped."""
        from resume_bot.automation import AnswerError
        from resume_bot.generate import confirmed_project

        proposals = checkpoints['proposals']
        if (checkpoints.get('facts') or {}).get('projects'):
            raise AnswerError('Suggested projects are available only when you have supplied no projects.')
        if not isinstance(decisions, list) or len(decisions) != len(proposals):
            raise AnswerError('Choose include or skip for every suggested project.')
        confirmed = []
        for index, (proposal, decision) in enumerate(zip(proposals, decisions)):
            if not isinstance(decision, dict) or type(decision.get('include')) is not bool:
                raise AnswerError('Choose include or skip for this project.', f'project.{index}')
            if not decision['include']:
                notes.append(f'Not included: suggested project "{proposal["name"]}".')
                continue
            stack = decision.get('stack', proposal['stack'])
            bullets = decision.get('bullets', proposal['bullets'])
            stack = [s for s in re.split(r'[,\n]', stack)] if isinstance(stack, str) else stack
            bullets = [b for b in bullets.split('\n')] if isinstance(bullets, str) else bullets
            if not isinstance(stack, list) or not isinstance(bullets, list):
                raise AnswerError('Project details are invalid.', f'project.{index}')
            try:
                project = confirmed_project(decision.get('name', proposal['name']), stack, bullets)
            except ValueError as exc:
                raise AnswerError(str(exc), f'project.{index}') from exc
            confirmed.append(project)
            notes.append(f'Confirmed by you: project "{project.split(" - ")[0]}".')
        checkpoints.pop('proposals')
        checkpoints.update(projects_reviewed=True, confirmed_projects=confirmed)

    @staticmethod
    def _certification_choices(checkpoints, notes, certifications):
        """The certifications the candidate says they have completed: recommendations they ticked, or names they
        typed. Recommendations left unticked are never printed, and nothing is added otherwise."""
        from resume_bot.automation import AnswerError
        from resume_bot.generate import plain

        if checkpoints.pop('certification_options', None) is None:
            return
        checkpoints['certifications_reviewed'] = True
        if not certifications:
            return
        if not isinstance(certifications, list) or len(certifications) > 8 or \
                any(not isinstance(name, str) for name in certifications):
            raise AnswerError('List up to 8 certifications you have completed.', 'certifications')
        facts = checkpoints['facts']
        have = {name.casefold() for name in facts.get('certifications') or []}
        for name in certifications:
            name = ' '.join(plain(name).split())
            if len(name) > 120:
                raise AnswerError('Keep each certification under 120 characters.', 'certifications')
            if name and name.casefold() not in have:
                facts.setdefault('certifications', []).append(name)
                have.add(name.casefold())
                notes.append(f'Confirmed by you: certification "{name}".')

    def decide_projects(self, owner, identifier, decisions, certifications=None):
        """Project decisions alone (no other question pending). Then the job continues."""
        from resume_bot.automation import AnswerError

        with closing(self.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT status, checkpoints, notice, execution FROM automation WHERE owner=? AND id=?',
                             (owner, identifier)).fetchone()
            checkpoints = json.loads(row['checkpoints']) if row else {}
            if not row or row['status'] != 'needs_input' or 'proposals' not in checkpoints:
                raise AnswerError('This resume is not waiting for project decisions.')
            if checkpoints.get('questions'):
                raise AnswerError('Confirm the drafted details together with the projects.')
            notes = json.loads(row['notice'] or '[]')
            self._project_choices(checkpoints, notes, decisions)
            self._certification_choices(checkpoints, notes, certifications)
            execution = self._finish_confirmation(row)
            db.execute("UPDATE automation SET status='queued',stage='Project choices saved; continuing',percent=max(percent,62),"
                       'error=NULL,next_retry=0,checkpoints=?,notice=?,updated=?,execution=? WHERE owner=? AND id=?',
                       (json.dumps(checkpoints), json.dumps(notes), time.time(), execution, owner, identifier))
        self.start()
        self.wake.set()

    def regenerate(self, owner, identifier, role):
        """A new resume for another role from a finished resume's verified facts (no new upload)."""
        from resume_bot.automation import AnswerError, CONSENT_VERSION, select_target

        role = select_target(role)
        with closing(self.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT facts, candidate, origin, notice, source, client FROM automation '
                             'WHERE owner=? AND id=?', (owner, identifier)).fetchone()
            if not row or not row['facts']:
                raise AnswerError('Only a finished resume can be regenerated.')
            facts = json.loads(row['facts'])
            origin = json.loads(row['origin']) if row['origin'] else self._legacy_origin(facts, row['notice'])
            new_id = self._version_id(db, owner, hashlib.sha256(
                json.dumps({'from': identifier, 'role': role.casefold()}).encode()).hexdigest())
            if not db.execute('SELECT 1 FROM automation WHERE owner=? AND id=?', (owner, new_id)).fetchone():
                payload = json.dumps({'consent': CONSENT_VERSION, 'role': role, 'regenerated_from': identifier})
                # The new role decides again: its work lines, skills and projects are drafted for it when the facts lack
                # them (a GCP resume regenerated for Java Backend gets Java Backend work lines to confirm, never GCP
                # lines on a Java resume).
                checkpoints = json.dumps({'source': facts, 'facts': facts})
                now = time.time()
                # A candidate's regenerated resume stays in the intake queue (source), like the one it came from.
                db.execute('INSERT INTO automation(owner,id,payload,checkpoints,created,updated,role,candidate,percent,stage,'
                           "origin,source,client,ai_model) VALUES (?,?,?,?,?,?,?,?,30,'Verified facts reused from an earlier "
                           "resume',?,?,?,?)",
                           (owner, new_id, payload, checkpoints, now, now, role, row['candidate'], json.dumps(origin),
                            row['source'], row['client'], self.selected_model()))
        self.start()
        self.wake.set()
        return new_id

    def _edit_sources(self, owner):
        """The owner's finished resumes (newest first): those with verified facts."""
        with closing(self.connection()) as db:
            rows = db.execute('SELECT id, candidate, role, facts, updated FROM automation WHERE owner=? AND facts IS NOT '
                              'NULL ORDER BY updated DESC', (owner,)).fetchall()
        return [{'id': row['id'], 'candidate': row['candidate'] or '', 'role': row['role'] or '',
                 'updated': row['updated'], 'facts': json.loads(row['facts'])} for row in rows]

    def edit_preview(self, owner, message='', identifier=None, jd=''):
        """AI Edit: the proposed changes for one resume (named in the request, or chosen), for approval. Nothing is
        changed here. A correction request and a job description can be given together."""
        from resume_bot.ai_edit import EditError, corrections, role_change, select_resume, tailor
        message, jd = ' '.join(str(message or '').split())[:2000], str(jd or '')[:20000]
        if not message and not jd.strip():
            raise EditError('Describe the correction, or paste a job description.')
        sources = self._edit_sources(owner)
        if identifier:
            # Per-resume AI Edit: exactly this resume, whatever names the request mentions.
            resume = next((item for item in sources if item['id'] == identifier), None)
            if not resume:
                raise EditError('Only a finished resume can be edited.')
        else:
            # Global AI Edit: the candidate by name, the resume by role (newest version); ask only when ambiguous.
            if not sources:
                raise EditError('There is no finished resume to edit yet.')
            kind, found = select_resume(sources, message)
            if kind == 'choose':
                return {'choose': [{'id': item['id'], 'candidate': item['candidate'], 'role': item['role'],
                                    'updated': item['updated'], 'versions': item['versions']} for item in found]}
            resume = found
        facts, role = resume['facts'], resume['role']
        versions = sum(1 for item in sources if item['candidate'].casefold() == resume['candidate'].casefold()
                       and item['role'].casefold() == role.casefold())
        result = {'id': resume['id'], 'candidate': resume['candidate'], 'role': role, 'updated': resume['updated'],
                  'versions': versions, 'edits': [], 'keywords': [], 'gaps': []}
        if jd.strip():
            tailored = tailor(facts, jd, role)
            result.update(keywords=tailored['keywords'], gaps=tailored['gaps'], edits=tailored['edits'],
                          strengths=tailored['strengths'])
        retarget = role_change(message, role) if message else None
        if retarget:
            result['edits'].append(retarget)  # regeneration for another role, through the same approval and apply
        elif message and not (jd.strip() and not re.search(r'\b(?:change|update|correct|fix|set|replace|add|remove|'
                                                            r'delete)\b', message, re.I)):
            def edit_model():
                model = self.workspace.ai()
                result['ai_model'] = model.model
                return model

            result['edits'] += corrections(facts, message, ai_factory=edit_model)
        if not result['edits'] and not result['keywords']:
            raise EditError('No change to propose: the resume already matches.')
        return result

    def compare(self, owner, identifier):
        """An AI Edit version beside the resume it came from: changed fields, role and ATS score of both."""
        from resume_bot.ai_edit import EditError, compare
        with closing(self.connection()) as db:
            row = db.execute('SELECT id, role, facts, payload, notice, updated FROM automation WHERE owner=? AND id=?',
                             (owner, identifier)).fetchone()
            if not row or not row['facts']:
                raise EditError('Only a finished resume can be compared.')
            source = json.loads(row['payload'] or '{}').get('edited_from')
            parent = db.execute('SELECT id, role, facts, updated FROM automation WHERE owner=? AND id=?',
                                (owner, source)).fetchone() if source else None
        if not parent or not parent['facts']:
            raise EditError('The original version is no longer available (it was deleted).')
        ats = {job['id']: (job.get('ats') or {}).get('ats_readiness') for job in self.list(owner)
               if job['id'] in (row['id'], parent['id'])}
        side = lambda item: {'id': item['id'], 'role': item['role'], 'updated': item['updated'], 'ats': ats.get(item['id'])}
        notes = [note for note in json.loads(row['notice'] or '[]') if note.startswith(('Edited by you', 'Tailored'))]
        return {'original': side(parent), 'edited': side(row), 'notes': notes,
                'changes': compare(json.loads(parent['facts']), json.loads(row['facts']))}

    def edit_apply(self, owner, identifier, edits, keywords=None, strengths=None, model=None):
        """A new version of a finished resume with the approved changes (the original stays). Every change is checked
        against the current facts; the new version is built by the normal pipeline (PDF, LaTeX, ATS, Overleaf)."""
        from resume_bot.ai_edit import EditError, apply_edits
        from resume_bot.automation import CONSENT_VERSION, select_target
        if not isinstance(edits, list) or len(edits) > 40:
            raise EditError('Choose the changes to apply.')
        keywords = [' '.join(str(k).split())[:60] for k in (keywords or []) if str(k).strip()][:40]
        if not edits and not keywords:
            raise EditError('Choose at least one change.')
        with closing(self.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT facts, candidate, role, origin, notice, source, client FROM automation '
                             'WHERE owner=? AND id=?', (owner, identifier)).fetchone()
            if not row or not row['facts']:
                raise EditError('Only a finished resume can be edited.')
            facts, role, notes = apply_edits(json.loads(row['facts']), edits)
            role = select_target(role or row['role'])
            origin = json.loads(row['origin']) if row['origin'] else self._legacy_origin(facts, row['notice'])
            # Work lines the user wrote or corrected are their own attested words.
            origin['bullets'] = list(dict.fromkeys([*origin.get('bullets', []), *(
                e['new'] for e in edits if isinstance(e, dict) and '.bullets.' in str(e.get('path')) and e.get('new'))]))
            if keywords:
                notes.append('Tailored to a job description: ' + ', '.join(keywords[:12]) + '.')
            now = time.time()
            new_id = hashlib.sha256(json.dumps({'from': identifier, 'edits': edits, 'keywords': keywords, 'at': now},
                                               sort_keys=True, default=str).encode()).hexdigest()
            strengths = [' '.join(str(s).split())[:40] for s in (strengths or []) if str(s).strip()][:4]
            payload = json.dumps({'consent': CONSENT_VERSION, 'role': role, 'regenerated_from': identifier,
                                  'edited_from': identifier, 'jd_keywords': keywords, 'jd_strengths': strengths})
            db.execute('INSERT INTO automation(owner,id,payload,checkpoints,created,updated,role,candidate,percent,stage,'
                       "origin,source,client,notice,ai_model) VALUES (?,?,?,?,?,?,?,?,30,'AI Edit approved: building the "
                       "new version',?,?,?,?,?)",
                       (owner, new_id, payload, json.dumps({'source': facts, 'facts': facts}), now, now, role,
                        facts.get('full_name') or row['candidate'], json.dumps(origin), row['source'], row['client'],
                        json.dumps(notes), model or self.selected_model()))
        self.start()
        self.wake.set()
        return new_id

    def answer(self, owner, identifier, answers, decisions=None, certifications=None, skills_confirmed=False,
               facts_confirmed=None, details_confirmed=None, readings_chosen=None):
        """Apply the candidate's answers to a job that needs input, then continue it where it stopped. When the
        same review also holds project suggestions, their decisions come with the answers (one confirmation).
        ``skills_confirmed``: the reviewer confirmed that the candidate has actually used every added skill.
        ``facts_confirmed``: {question id: [facts the candidate confirmed by name]}, the tools, numbers and leadership a
        ticked AI line states beyond the candidate's own details (resume_bot.claims).
        ``details_confirmed``: {question id: {position in its ``line_details``: [details]}}, the details the candidate ticked for
        their own short lines (resume_bot.detail).
        ``readings_chosen``: {note: the reading the candidate chose for it, or '' to keep the note as typed}
        (resume_bot.readings); a note left out keeps the reading used without asking, if it has one."""
        from resume_bot.automation import AnswerError, added_skills, apply_answers
        from resume_bot.claims import line_facts, reviewable

        with closing(self.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT status, checkpoints, notice, origin, execution FROM automation WHERE owner=? AND id=?',
                             (owner, identifier)).fetchone()
            if not row or row['status'] != 'needs_input':
                raise AnswerError('This resume is not waiting for your answers.')
            checkpoints = json.loads(row['checkpoints'])
            project_notes = []
            if (checkpoints.get('facts') or {}).get('projects'):
                checkpoints.pop('proposals', None)
            if 'proposals' in checkpoints and checkpoints.get('questions'):
                self._project_choices(checkpoints, project_notes, decisions)
            if checkpoints.get('document_intake'):
                note = answers.get('source_text') if isinstance(answers, dict) else None
                if not isinstance(note, str) or not 20 <= len(note.strip()) <= 7500:
                    raise AnswerError('Add the missing candidate facts (20-7500 characters).', 'source_text')
                checkpoints['source'] += '\nCandidate-provided facts:\n' + note.strip()
                for field in ('document_intake', 'draft', 'questions'):
                    checkpoints.pop(field, None)
                confirmed = ['Candidate supplied additional facts alongside document evidence.']
            elif 'identity_intake' in checkpoints:
                note = answers.get('source_text') if isinstance(answers, dict) else None
                if not isinstance(note, str) or not 20 <= len(note.strip()) <= 7500:
                    raise AnswerError('Add a short factual work or education history (20-7500 characters).',
                                      'source_text')
                identity = checkpoints.pop('identity_intake')
                prefix = 'Full name: ' + identity['full_name'] + '\nPhone: ' + identity['phone'] + '\n'
                if identity.get('email'):
                    prefix += 'Email: ' + identity['email'] + '\n'
                checkpoints['source'] = prefix + '\nCandidate-provided facts:\n' + note.strip()
                checkpoints.pop('questions', None)
                confirmed = ['Candidate supplied additional source facts for AI extraction.']
            else:
                draft = checkpoints.pop('draft')
                questions = [reviewable(question, draft) for question in checkpoints.pop('questions')]
                offered = {item['note']: item for item in checkpoints.pop('note_readings', None) or []}
                chosen = readings_chosen if isinstance(readings_chosen, dict) else {}
                for note, pick in chosen.items():
                    if note not in offered or not isinstance(pick, str) or pick and pick not in offered[note]['readings']:
                        raise AnswerError('That reading of your note was not offered. Reload the page and choose again.',
                                          'readings')
                if 'readings' in checkpoints:  # asked once: a later review never asks about the readings again
                    checkpoints['readings_chosen'] = dict(chosen)
                from resume_bot.factcheck import confirmations
                ticked = {}  # question id -> the confirmed lines that came from an AI suggestion
                detailed = {}  # a candidate's line with the details they ticked -> their line as they wrote it
                facts = apply_answers(draft, questions, answers, skills_confirmed=skills_confirmed is True,
                                      facts_confirmed=facts_confirmed, ticked=ticked,
                                      details_confirmed=details_confirmed, detailed=detailed,
                                      readings_chosen=[note for note, pick in chosen.items() if pick])
                # Skills the candidate's own facts never named, added with the explicit confirmation of use: listed,
                # but recorded as candidate-confirmed, never as verified from the source (verified_request).
                added = list(dict.fromkeys(skill for question in questions if question['field'] == 'skills'
                                           for skill in added_skills(question, facts['skills'])))
                for question in questions:
                    if question['field'] == 'bullets' and question.get('carry'):
                        # The candidate's lines about another field's work stay in the facts, for other roles.
                        job = facts['experience'][question['entry']]
                        job['bullets'] += [line for line in question['carry'] if line not in job['bullets']]
                    if question['field'] == 'skills' and question.get('carry'):
                        # Skills for other fields stay in the facts (off this role's resume, kept for other roles).
                        have = {s.casefold() for s in facts['skills']}
                        facts['skills'] += [s for s in question['carry'] if s.casefold() not in have]
                checkpoints['facts'] = facts
                self._certification_choices(checkpoints, project_notes, certifications)
                if any(question['field'] == 'bullets' for question in questions):
                    checkpoints['drafts_reviewed'] = True  # a job left without lines is not asked about again
                if any(question['field'] == 'skills' for question in questions):
                    checkpoints['skills_reviewed'] = checkpoints.pop('skills_review_role', True)
                if any(question['field'] == 'project_details' for question in questions):
                    checkpoints['project_details_reviewed'] = True
                # What the candidate confirmed for a job (their own words, or AI drafts they reviewed and kept) is their
                # attested work. An unconfirmed draft never reaches the resume: it only ever lives in the review card.
                typed = [line for question in questions if question['field'] == 'bullets'
                         for line in facts['experience'][question['entry']]['bullets']
                         # Asked only about details: a line left as it was is not confirmed anew (an old AI draft stays one).
                         if question.get('suggestions') or not question.get('line_details')
                         or line not in str(question.get('value') or '').splitlines()]
                suggested = [line for lines in ticked.values() for line in lines]
                if typed or added or suggested or any(q.get('suggestions') or q.get('line_details') for q in questions):
                    origin = json.loads(row['origin']) if row['origin'] else {'bullets': []}
                    origin['bullets'] = list(dict.fromkeys([*origin['bullets'], *typed]))
                    if suggested:
                        # AI lines the candidate confirmed: theirs to print, but never "verified from the source".
                        origin['confirmed_lines'] = list(dict.fromkeys([*origin.get('confirmed_lines', []), *suggested]))
                    if detailed:
                        origin['detailed'] = {**origin.get('detailed', {}), **detailed}
                    # What was confirmed by name for each line, and what was offered and not ticked: the final check before
                    # the PDF judges the printed text by these (resume_bot.factcheck).
                    named_facts, unticked = confirmations(questions, ticked, facts_confirmed, details_confirmed)
                    origin['confirmed_facts'] = {**origin.get('confirmed_facts', {}), **named_facts}
                    known = {' '.join(line.split()).casefold() for line in origin['bullets']}
                    origin['unticked'] = [line for line in dict.fromkeys([*origin.get('unticked', []), *unticked])
                                          if ' '.join(line.split()).casefold() not in known]
                    if added:
                        origin['confirmed_skills'] = list(dict.fromkeys([*origin.get('confirmed_skills', []), *added]))
                    db.execute('UPDATE automation SET origin=? WHERE owner=? AND id=?',
                               (json.dumps(origin), owner, identifier))
                def kept_draft(question):
                    """Drafts are only suggestions: "AI draft" when one of them was ticked."""
                    return bool(ticked.get(question['id']) if question['field'] in ('bullets', 'project_details')
                                else question.get('drafted'))

                confirmed = [('Reviewed and confirmed by you (AI draft): ' if kept_draft(question) else
                              'Confirmed by you: ') + re.sub(r' \((?:AI draft|with AI suggestions)\)$', '',
                                                            question['label']) + '.'
                             for question in questions
                             if question['field'] != 'project_details' or (answers.get(question['id']) or '').strip()
                             or ticked.get(question['id'])]
                named = list(dict.fromkeys(fact for question in questions if ticked.get(question['id'])
                                           for fact in question.get('confirm_facts') or []
                                           if any(fact in (line_facts(question, line) or []) for line in ticked[question['id']])))
                if named:
                    confirmed.append("Confirmed by name for the ticked lines, not in the candidate's own details "
                                     f'({len(named)}): ' + ', '.join(named[:12]) + ('...' if len(named) > 12 else '')
                                     + '.')
                if detailed:
                    confirmed.append(f'Details confirmed for the candidate\'s own lines ({len(detailed)}): '
                                     + '; '.join(list(detailed.values())[:4]) + ('...' if len(detailed) > 4 else ''))
                picked = [pick for pick in chosen.values() if pick]
                if picked:
                    confirmed.append(f'Readings chosen for the candidate\'s short notes ({len(picked)}): '
                                     + '; '.join(picked[:4]) + ('...' if len(picked) > 4 else ''))
                if added:
                    confirmed.append("Added with your confirmation of use, not in the candidate's own details "
                                     f'({len(added)}): ' + ', '.join(added[:12]) + ('...' if len(added) > 12 else '')
                                     + '.')
            execution = self._finish_confirmation(row)
            db.execute("UPDATE automation SET status='queued',stage='Answers saved; continuing',error=NULL,"
                       'next_retry=0,checkpoints=?,notice=?,updated=?,execution=? WHERE owner=? AND id=?',
                       (json.dumps(checkpoints), json.dumps(confirmed + project_notes), time.time(),
                        execution, owner, identifier))
        self.start()
        self.wake.set()

    @staticmethod
    def _finish_confirmation(row):
        from resume_bot.execution import Execution

        if not row['execution']:
            return None
        execution = Execution(json.loads(row['execution']))
        execution.finish()
        return json.dumps(execution.events)

    def start(self):
        with self.lock:
            if self.thread is None or not self.thread.is_alive():
                self.thread = Thread(target=self._run, name='resumeops-automation', daemon=True)
                self.thread.start()

    def stop(self):
        self.stopping.set()
        self.wake.set()
        if self.thread:
            self.thread.join(timeout=2)

    def _run(self):
        while not self.stopping.is_set():
            try:
                with closing(sqlite3.connect(self.worker_path, timeout=0.25)) as guard:
                    guard.execute('BEGIN EXCLUSIVE')
                    self._consume()
            except sqlite3.Error:
                if not self.workspace.root.is_dir():
                    return
                self.stopping.wait(1)

    def _consume(self):
        with closing(self.connection()) as db, db:
            db.execute("UPDATE automation SET status='queued' WHERE status='processing'")
        self._recheck_stale_questions()
        self._backfill_labels()
        while not self.stopping.is_set():
            if not self.workspace.automation_ready() or self.paused():
                self.stopping.wait(3)
                continue
            with closing(self.connection()) as db, db:
                job = db.execute(self.FAIR.format(where="status IN ('queued','retrying') AND next_retry<=?")
                                 + ' LIMIT 1', (time.time(),)).fetchone()
                if job and not db.execute("UPDATE automation SET status='processing',updated=? WHERE owner=? AND id=? "
                                          "AND status IN ('queued','retrying')",
                                          (time.time(), job['owner'], job['id'])).rowcount:
                    continue  # cancelled or deleted since it was chosen: choose again
            if job:
                try:
                    self._prepare(job)
                finally:
                    self._release_idle_model(job)
            else:
                self.wake.wait(3)
                self.wake.clear()

    def _release_idle_model(self, job):
        """Unload a model from the dedicated ResumeOps Ollama server when no waiting job is pinned to it (the shared
        service's model is never touched). One model is loaded at a time; this frees its memory between jobs."""
        model = job['ai_model'] if 'ai_model' in job.keys() else None
        try:
            with closing(self.connection()) as db:
                row = db.execute('SELECT ai_model FROM automation WHERE owner=? AND id=?', (job['owner'], job['id'])
                                 ).fetchone()
                model = (row['ai_model'] if row else None) or model
                if not model:
                    return
                waiting = db.execute("SELECT 1 FROM automation WHERE status IN ('queued','retrying','processing') "
                                     'AND ai_model=? LIMIT 1', (model,)).fetchone()
            if not waiting:
                from resume_bot.model_runtime import release
                release(self.workspace.ai(model))
        except (sqlite3.Error, OSError, ValueError):
            pass  # an idle model still unloads after its keep-alive period

    def _recheck_stale_questions(self):
        """A job waiting on questions that an older extraction asked is read again from its original
        upload: an extraction fix must not leave a user answering for facts the resume already states.
        Unanswered jobs only; the candidate's answers and confirmed choices are never discarded."""
        from resume_bot.automation import EXTRACTION_VERSION
        from resume_bot.execution import Execution

        with closing(self.connection()) as db, db:
            rows = db.execute("SELECT owner, id, checkpoints, execution FROM automation WHERE status='needs_input'").fetchall()
            for row in rows:
                checkpoints = json.loads(row['checkpoints'] or '{}')
                obsolete_projects = (checkpoints.get('proposals') and
                                     (checkpoints.get('facts') or {}).get('projects'))
                stale_extraction = ('questions' in checkpoints and isinstance(checkpoints.get('source'), str)
                                    and checkpoints.get('extraction') != EXTRACTION_VERSION)
                if not obsolete_projects and not stale_extraction:
                    continue
                if obsolete_projects:
                    checkpoints.pop('proposals')
                for key in ('questions', 'draft', 'extraction'):
                    checkpoints.pop(key, None)
                execution = Execution(json.loads(row['execution'] or '[]'))
                execution.finish('cancelled', 'This question was replaced by updated candidate review rules.')
                db.execute("UPDATE automation SET status='queued',stage='Preparing updated candidate review',"
                           "error=NULL,next_retry=0,checkpoints=?,updated=?,execution=? WHERE owner=? AND id=? "
                           "AND status='needs_input'",
                           (json.dumps(checkpoints), time.time(), json.dumps(execution.events) if execution.events else None,
                            row['owner'], row['id']))

    def _backfill_labels(self):
        """History labels (role, candidate) for jobs handed off before they were recorded, read from the job's
        own verified build request. A request is used only when its owner and job id match the row."""
        from resume_bot.workflow import load_roles, normalize_request, role_name

        load_roles()
        with closing(self.connection()) as db, db:
            rows = db.execute('SELECT owner, id, job, role, candidate FROM automation '
                              'WHERE job IS NOT NULL AND (role IS NULL OR candidate IS NULL)').fetchall()
            for row in rows:
                try:
                    packet = json.loads((self.workspace.private_inbox / row['job']).read_text(encoding='utf-8'))
                    profile, target = normalize_request(packet)
                    if not target or target.get('automation_owner') != row['owner'] or target.get('automation_id') != row['id']:
                        continue
                    role, candidate = role_name(target), profile.get('full_name')
                except (OSError, ValueError, KeyError, TypeError):
                    continue
                db.execute('UPDATE automation SET role=COALESCE(role,?), candidate=COALESCE(candidate,?) '
                           'WHERE owner=? AND id=?', (role, candidate, row['owner'], row['id']))

    def _prepare(self, job):
        from resume_bot import privacy
        from resume_bot.cancellation import Cancellation, Cancelled, cancellable
        from resume_bot.execution import Execution, observe
        from resume_bot.ollama import ModelTooSlow

        key = (job['owner'], job['id'])
        running = Cancellation()

        def save(events):
            # Also called from the GPU telemetry thread, every few seconds while the AI works: a cancellation saved by
            # another process is noticed here.
            try:
                with closing(self.connection()) as db, db:
                    self._update(db, key, 'execution=?', (json.dumps(events),))
            except Cancelled:
                running.cancel()

        execution = Execution(json.loads(job['execution'] or '[]') if 'execution' in job.keys() else [], save)
        self.running[key] = running
        try:
            if execution.current:
                execution.finish('interrupted', 'Preparation restarted before this stage finished.')
            # privacy.scope: what this job learns of its candidate (to withhold from a cloud model) ends with it. Its
            # name in the cloud usage log is this row's: its id and when the row was made. Both preparations of the row
            # (the drafts, then the sections) and its retries share it; the same request sent again after its job was
            # deleted is a new row, not held to the models the earlier one moved off.
            created = job['created'] if 'created' in job.keys() else None
            name = job['id'] if created is None else f"{job['id']}@{created:.3f}"
            with observe(execution), cancellable(running), privacy.scope(name):
                self._prepare_observed(job, execution)
        except ModelTooSlow as stop:
            self._too_slow(key, execution, str(stop), stop.rate)
        except Cancelled:
            logging.getLogger('resumeops.automation').info('Preparation of %s was cancelled', job['id'][:12])
        finally:
            self.running.pop(key, None)

    def _prepare_observed(self, job, execution):
        from resume_bot.automation import (EXTRACTION_VERSION, NeedsInput, inferred_years, merge_attested,
                                           role_intelligence, skill_evidence, source_profile, tailor_role,
                                           unsupported_skills, verified_request)
        from resume_bot.generate import (GENERIC_TOOLS, content_problems, draft_role_content, is_job_title,
                                         lacks_role_core, present_for_role, propose_projects,
                                         role_vocabulary, same_field, skill_fits_role, skill_groups, split_project,
                                         technical_job, without_note, work_skills, named_tools, catalog_terms, draft_lines,
                                         job_level, minimum_lines,
                                         other_field_tools, catalog_skill_suggestions, SKILL_BREADTH,
                                         SKILL_SUGGESTIONS)
        from resume_bot.workflow import ROLES
        from resume_bot.workflow import matched_terms
        from resume_bot.standards import SPECIFIC_WORDS
        from resume_bot.cancellation import check
        from resume_bot.execution import skip, stage
        from resume_bot.facts_quality import normalize_facts
        from resume_bot.ollama import OllamaError, OllamaUnavailableError

        key = (job['owner'], job['id'])
        # A candidate's application (started by the operator, who confirms the drafts on the candidate's behalf):
        # drafts and proposed projects name only the candidate's own technologies (generate.evidence_tools).
        grounded = 'source' in job.keys() and job['source'] == INTAKE_SOURCE
        checkpoints = json.loads(job['checkpoints'])
        request = json.loads(job['payload'])
        updated = lambda: time.time()
        previous_progress, previous_write = None, 0.0

        def progress(percent, stage):
            nonlocal previous_progress, previous_write
            check()
            now = time.monotonic()
            if previous_progress == (percent, stage) and now - previous_write < 1:
                return  # Streaming chunks often carry the same visible progress; keep one heartbeat per second.
            with closing(self.connection()) as db, db:
                self._update(db, key, 'percent=max(percent,?),stage=?,updated=?', (percent, stage, updated()))
            previous_progress, previous_write = (percent, stage), now

        def checkpoint(name, value):
            checkpoints[name] = value
            with closing(self.connection()) as db, db:
                self._update(db, key, 'checkpoints=?,updated=?', (json.dumps(checkpoints), updated()))
            return value

        def extract():
            if 'profile' in request:
                return request['profile']
            if 'documents' in request:
                sources = []
                for index, item in enumerate(request['documents'], 1):
                    progress(12, f'File extraction: reading document {index} of {len(request["documents"])}')
                    try:
                        text = self.workspace.read_automation_source(item['extension'], base64.b64decode(item['document']))
                    except ValueError as error:
                        raise ValueError(f'Document {index}: {error}') from error
                    sources.append(f'Candidate evidence document {index}\n{text}')
                    if sum(map(len, sources)) > 75000:
                        raise ValueError('The combined document text is too long. Submit fewer documents.')
                if request.get('background'):  # the note typed beside the documents is read with them
                    sources.append('Candidate-provided facts\n' + request['background'])
                    if sum(map(len, sources)) > 75000:
                        raise ValueError('The combined document text is too long. Submit fewer documents.')
                return '\n\n'.join(sources)
            progress(12, 'File extraction: reading the resume')
            return self.workspace.read_automation_source(request['extension'], base64.b64decode(request['document']))

        def extraction_progress(metrics):
            fields = min(metrics.get('fields_emitted', 0), 15)
            progress(12 + fields * 8 // 15, f'File extraction: candidate facts with Ollama ({fields} fields)')

        def ranking_progress(metrics):
            fields = min(metrics.get('fields_emitted', 0), 8)
            progress(40 + fields * 7 // 8, 'AI resume generation: ordering evidence for the role')

        def summary_progress(metrics):
            progress(48 + min(6, metrics.get('chunks', 0) // 20), 'AI resume generation: writing the summary')

        def proposal_progress(metrics):
            progress(56 + min(3, metrics.get('chunks', 0) // 60), 'Project selection: proposing role-specific projects')

        def draft_progress(metrics):
            progress(28 + min(1, metrics.get('chunks', 0) // 200), 'AI drafting role-specific content for your review')

        def offer_certifications(facts):
            """Certifications worth earning for the role, shown unticked in the review card (once per resume):
            only those the candidate ticks as completed are printed. An application is reviewed by the operator, who
            cannot know which courses the candidate completed: its certifications are only the ones the candidate
            listed (seen live: a recommended certification ticked in review was printed as the candidate's)."""
            from resume_bot.certifications import recommended_certifications
            if not checkpoints.get('certifications_reviewed') and not grounded:
                checkpoints['certification_options'] = recommended_certifications(
                    {'role': intelligence['role'], 'keywords': intelligence['terms'], 'role_title': intelligence['label']},
                    facts.get('certifications') or [])

        def wait_for_confirmation(db, label, message, percent):
            execution.start('confirmation', status='awaiting_confirmation', publish=False)
            self._update(db, key, "status='needs_input',stage=?,error=?,percent=COALESCE(?,percent),"
                                  'checkpoints=?,updated=?,execution=?',
                         (label, message, percent, json.dumps(checkpoints), updated(), json.dumps(execution.events)))

        try:
            if 'regenerated_from' in request:
                skip('submission', 'This version used the previously validated submission.')
            if not ('extension' in request or 'documents' in request):
                skip('files', 'This request uses typed or previously verified facts.')
            source = checkpoints.get('source')
            if source is None and 'identity' in request and 'documents' not in request:
                identity = request['identity']
                background = request.get('background') or ''
                if background:
                    source = 'Full name: ' + identity['full_name'] + '\nPhone: ' + identity['phone'] + '\n'
                    if identity.get('email'):
                        source += 'Email: ' + identity['email'] + '\n'
                    source += '\nCandidate-provided facts:\n' + background
                    source = checkpoint('source', source)
                else:
                    checkpoints['identity_intake'] = identity
                    checkpoints['questions'] = [{'id': 'source_text', 'section': 'profile', 'entry': None,
                                                 'field': 'source_text',
                                                 'label': 'Your actual work or education',
                                                 'explanation': 'Share your actual employer, title, dates, college '
                                                                'or completed project details. AI writes the resume '
                                                                'but cannot discover your career from a phone number.',
                                                 'value': ''}]
                    with closing(self.connection()) as db, db:
                        wait_for_confirmation(db, 'Awaiting real work or education facts',
                                              'A name and phone cannot establish work history or education. '
                                              'Add a short factual note or upload an existing resume.', 20)
                    return
            if source is None:
                if 'profile' not in request:
                    stage('files')
                source = checkpoint('source', extract())
            model = self.workspace.ai(job['ai_model'] if 'ai_model' in job.keys() else None)
            with closing(self.connection()) as db, db:
                self._update(db, key, 'ai_model=COALESCE(ai_model,?)', (model.model,))
            facts = checkpoints.get('facts')
            if facts is None:
                stage('facts')
                progress(20, 'Candidate fact validation')
                facts = checkpoint('facts', source if isinstance(source, dict) else
                                   source_profile(source, model, extraction_progress,
                                                  identity=request.get('identity'),
                                                  evidence_documents='documents' in request,
                                                  attested=request.get('attested')))
            elif request.get('regenerated_from'):
                skip('facts', 'Verified candidate facts reused from the previous resume.')
            if request.get('attested'):
                facts = merge_attested(facts, request['attested'])  # idempotent: safe after answers and retries
            # The same facts, tidied: skills typed without commas split into their technologies with proper names,
            # lower-case titles and institutions title-cased, a sentence typed as both work and project kept once
            # (with the project), placeholders dropped. Only spelling and case change (resume_bot.facts_quality).
            facts = normalize_facts(facts)
            from resume_bot import privacy
            privacy.learn(facts)  # from here on a cloud model sees these facts only with the identity withheld
            supplied_projects = facts.get('projects') or []
            offer_projects = not supplied_projects and not checkpoints.get('projects_reviewed')
            if supplied_projects:
                checkpoints.pop('proposals', None)
            execution.finish()
            with closing(self.connection()) as db, db:
                self._update(db, key, 'candidate=?', (facts.get('full_name'),))
            role = request['role']
            years = request.get('years')
            if years is None:
                years = inferred_years(facts)
            intelligence = checkpoints.get('role')
            if intelligence is None:
                stage('role')
                progress(26, f'Selected role analysis: {role}')
                intelligence = checkpoint('role', role_intelligence(role, self.workspace.root))
            if request.get('jd_keywords'):
                # AI Edit, tailored to a job description: its keywords the candidate's facts show lead the role's
                # terms (skills and evidence order, ATS keywords). Content still comes from the facts only.
                jd_terms = [t for t in request['jd_keywords'] if isinstance(t, str)]
                intelligence = {**intelligence, 'terms': list(dict.fromkeys([*jd_terms, *intelligence['terms']]))}
            if request.get('jd_strengths'):
                # The Career Objective's two priorities, as the job description asks for them (within the role's
                # approved priorities: the objective stays role-wide and names no tools, projects or business areas).
                intelligence = {**intelligence, 'jd_strengths': [s for s in request['jd_strengths'] if isinstance(s, str)]}
            target = {'role': intelligence['role'], 'keywords': intelligence['terms']}
            label = intelligence['label']
            # A designation is never a skill, and extraction notes are never resume text (any source, including a
            # resume regenerated from earlier facts).
            positions = [entry['position'] for entry in facts['experience']]
            facts = {**facts, 'skills': [s for s in facts.get('skills', []) if not is_job_title(s, positions)],
                     'education': [{**entry, 'degree': without_note(entry['degree']) or entry['degree'],
                                    'details': without_note(entry.get('details', ''))} for entry in facts['education']]}
            # The candidate's own work lines (documents, form, or typed answers), as opposed to AI drafts.
            origin = json.loads(job['origin']) if job['origin'] else None
            if origin is None:
                origin = {'bullets': [line for entry in facts['experience'] for line in entry['bullets']]}
                with closing(self.connection()) as db, db:
                    self._update(db, key, 'origin=?', (json.dumps(origin),))
            # Work and skill drafts are reviewed together. When no projects were supplied, the same review can
            # offer optional project ideas. Drafts never become resume content unconfirmed.
            # Jobs to draft: those without lines, and technical jobs whose lines barely touch the selected role, when
            # the job is in another field (a career change) or most of its lines are another field's work (a React.js
            # resume regenerated from GCP lines): the selected role decides the experience section.
            core = [t for t in role_vocabulary(target) if not matched_terms(GENERIC_TOOLS, t)]
            tools = sorted(set(named_tools()) | set(catalog_terms()))
            from resume_bot.claims import without_points
            from resume_bot.detail import draft_line_details
            thin = lambda entry: (technical_job(entry['position'])
                                  and sum(bool(matched_terms(core, line)) for line in entry['bullets']) < 2
                                  and (not same_field(entry['position'], label)
                                       or 2 * sum(bool(other_field_tools(line, tools, target)) for line in entry['bullets'])
                                       > len(entry['bullets'])))
            for_role = lambda entry: [line for line in entry['bullets'] if not other_field_tools(line, tools, target)]
            # How the candidate's short notes read as lines (resume_bot.readings): the model reads, the code accepts only the note
            # with its verb; a note that can mean different work is asked about. Read once for the resume, for every model.
            readings = checkpoints.get('readings')
            if readings is None:
                from resume_bot.readings import needs_reading, read_notes
                places = {line: entry['position'] or entry.get('company') or '' for entry in facts['experience'] for line in entry['bullets']}
                places.update({line: split_project(project)[0] for project in supplied_projects for line in split_project(project)[2]})
                notes = [line for line in places if needs_reading(line)]
                if notes:
                    stage('draft')
                    progress(27, 'Reading your notes as resume lines')
                readings = checkpoint('readings', read_notes(notes, label, model, places=places, on_progress=draft_progress)
                                      if notes else {})
            from resume_bot.readings import applied, chosen_readings, stands_for_work
            read = chosen_readings(readings, checkpoints.get('readings_chosen'))
            # Only lines that tell a piece of work, as they will read, count towards a job's depth: four notes of four words
            # never stand for a job, however many there are (resume_bot.readings.stands_for_work).
            specific = lambda lines: [line for line in applied(lines, read) if stands_for_work(line, SPECIFIC_WORDS)]
            # A technical job whose own lines for the role cover less than half of the lines it is drafted to (about
            # eight for the current job, seven for the one before, fewer for older ones) gets drafted additions for
            # the candidate to confirm: two stated lines never stand for a whole job. Jobs with substantial own
            # content keep exactly what the candidate wrote.
            sparse = lambda index, entry: (technical_job(entry['position']) and 2 * len(specific(
                [line for line in entry['bullets'] if not other_field_tools(line, tools, target)]))
                < draft_lines(index, entry['position'], job_level(index, entry['position'], years)))
            # Wherever something is reviewed anyway, a job with fewer own lines than its level needs gets additions too, and
            # short lines get details to tick (resume_bot.detail): 38 of 65 jobs on an unseen set (25 Dec 2026) said too
            # little. A resume that needs no review is never stopped for either.
            few = lambda index, entry: (technical_job(entry['position']) and bool(entry['bullets'])
                                        and len(specific(for_role(entry))) < minimum_lines(index, entry['position'], years))
            # Every upload gets this, including one that states only employers and dates (a candidate form): the
            # AI drafts the work and skills for the selected role and the candidate confirms them once. A resume
            # asks about sparse work and skills. Projects come from candidate evidence or explicit confirmation.
            missing = ([] if checkpoints.get('drafts_reviewed') else
                       [index for index, entry in enumerate(facts['experience'])
                        if not entry['bullets'] or thin(entry) or sparse(index, entry)])
            role_skills = [s for s in facts['skills'] if skill_fits_role(s, target)]
            # A resume without a single skill for the role is never built: the skills are asked (with AI
            # suggestions) until at least one the candidate has used is confirmed.
            need_skills = not role_skills or (lacks_role_core(role_skills, target)
                                              and checkpoints.get('skills_reviewed') != label)
            # A short skills list for the role (fewer than SKILL_BREADTH) is reviewed once against the role's
            # Technical Skills catalog, its recruiter-style categories, so the section can cover what the role's job
            # descriptions ask for. Each catalog skill arrives unticked: only the ones the candidate ticks are listed.
            catalog = catalog_skill_suggestions(target, role_skills)
            breadth = (not need_skills and len(role_skills) < SKILL_BREADTH and bool(catalog)
                       and checkpoints.get('skills_reviewed') != label)
            questions, thin_jobs = [], []
            work = {}
            # A note that can mean different work is a question worth a review, for the candidate only: an operator preparing
            # an application cannot know which act a note meant, so there only the readings used without asking print.
            current = {line for entry in facts['experience'] for line in entry['bullets']} | {
                line for project in supplied_projects for line in split_project(project)[2]}
            asking = not grounded and 'readings_chosen' not in checkpoints and any(
                entry.get('ask') and note in current for note, entry in readings.items())
            reviewed = missing or need_skills or breadth or asking or not checkpoints.get('project_details_reviewed') and any(
                len(split_project(project)[2]) < PROJECT_THIN for project in supplied_projects)
            if reviewed and not checkpoints.get('drafts_reviewed'):
                missing = [index for index, entry in enumerate(facts['experience']) if index in missing or few(index, entry)]
            if missing or need_skills or breadth:
                stage('draft')
                progress(28, f'AI drafting {label} content for your review')
                # Drafts may use the role's catalog tools: a line naming a tool the candidate has not listed is never
                # pre-filled, it arrives as an unticked suggestion (_draft_question), so it is printed only when ticked.
                # No work is drafted from a title, dates or skills: only what the candidate's related notes say together.
                _, skills = draft_role_content(facts, target, label, years, [], need_skills, model,
                                               draft_progress, grounded=False)
                work = self._without_guesses(facts, target, label, self._work_from_notes(
                    facts, target, label, years, missing, for_role, model, draft_progress))
                # A job without lines is always asked about; a thin job that already has lines only when there is something
                # to tick for it, which is known once ordinary work with their own tools is added below (``to_tick``).
                asked = {index: self._draft_question(facts, index, work.get(index), label,
                                                     [line for line in facts['experience'][index]['bullets']
                                                      if other_field_tools(line, tools, target)], grounded,
                                                     asked=() if grounded else tuple(readings)) for index in missing}
                questions = [question for index, question in asked.items()
                             if not facts['experience'][index]['bullets'] or work.get(index)]
                thin_jobs = [question for question in asked.values() if question not in questions]
                if need_skills or breadth:
                    # The box holds only the candidate's own skills. AI suggestions arrive unticked beside it and
                    # reach the resume only when ticked: pre-filled suggestions were confirmed with one click. The
                    # role's catalog skills follow the AI's, grouped by Technical Skills category.
                    have = {s.casefold() for s in role_skills}
                    offered = list(dict.fromkeys([*(s for s in skills if s.casefold() not in have),
                                                  *catalog_skill_suggestions(target, [*role_skills, *skills])]))
                    offered = offered[:SKILL_SUGGESTIONS]
                    questions.append({
                        'id': 'skills', 'section': 'profile', 'entry': None, 'field': 'skills', 'drafted': bool(skills),
                        'label': f'Skills for {label}' + (' (with AI suggestions)' if offered else ''),
                        'explanation': (('None of the skills you confirmed is used for ' + label + '. '
                                         if checkpoints.get('skills_reviewed') == label else '')
                                        + (f'Your skills that fit {label}. Tick every suggestion you have used, so the '
                                           'Technical Skills section covers the role; add or remove any.' if offered else
                                           'List the tools and technologies you have used, separated by commas.')),
                        'value': ', '.join(role_skills),
                        'suggestions': offered,
                        'suggestion_groups': skill_groups(offered, ROLES.get(intelligence['role'], {})) if offered else [],
                        # Skills for other fields stay in the candidate's facts, off this role's resume.
                        'carry': [s for s in facts['skills'] if s not in role_skills],
                        # What the candidate's own facts state: a confirmed skill this text never names is an
                        # addition, accepted only with the explicit confirmation of use and recorded as
                        # candidate-confirmed, never as verified from the source (apply_answers).
                        'evidence': skill_evidence(facts)})
                    checkpoints['skills_review_role'] = label
            if not checkpoints.get('project_details_reviewed'):
                from resume_bot.ai_sections import needs_points
                from resume_bot.claims import reviewable
                # A project told in a line or two gets AI-suggested details (its architecture, data, integrations,
                # testing, deployment, a problem solved), each an unticked suggestion printed only when ticked.
                thin_projects = [(index, project) for index, project in enumerate(supplied_projects)
                                 if len(split_project(project)[2]) < PROJECT_THIN and not needs_points(project)]
                details = checkpoints.get('project_suggestions')
                if details is None and thin_projects:
                    stage('draft')
                    progress(29, 'AI drafting project detail suggestions for your review')
                    details = checkpoint('project_suggestions', self._points_from_notes(
                        facts, thin_projects, label, years, model, draft_progress))
                for index, project in thin_projects:
                    name, _, points = split_project(project)
                    offered = self._supported_drafts((details or {}).get(str(index)) or [], points)
                    if len(points) >= 2 and not offered:
                        continue  # two complete points and nothing to suggest: nothing to ask
                    question = {'id': f'projects.{index}.details', 'section': 'projects', 'entry': index,
                                'field': 'project_details', 'drafted': bool(offered),
                                'label': f'Additional details for {name}' + (' (with AI suggestions)' if offered else ''),
                                'value': '', 'explanation': (
                                    'AI joined related notes about this project. Tick only what was '
                                    'actually done in this project; add any other fact, one per line, or leave it '
                                    'blank to keep the details already provided.' if offered else
                                    'Add any missing facts about what you built, what you personally did, and the '
                                    'technologies you used. Enter one fact per line, or leave this blank to keep the '
                                    'details already provided.')}
                    if offered:
                        question['suggestions'] = offered
                        question['suggestions_legend'] = 'AI-suggested project details (tick only work actually done)'
                    questions.append(reviewable(question, facts))
            if questions or asking:  # a resume is never stopped for its thin jobs alone
                questions = self._with_line_details(facts, [*questions, *thin_jobs], for_role, label, checkpoints, lambda lines: checkpoint(
                    'line_details', draft_line_details(facts, lines, label, model, draft_progress)), grounded, target, years)
                to_tick = lambda q: (q['field'] != 'bullets' or q.get('suggestions') or q.get('line_details')  # noqa: E731
                                     or not facts['experience'][q['entry']]['bullets'])
                questions = [question for question in questions if to_tick(question)]
            if questions or asking:
                proposals = []
                if offer_projects:
                    proposals = checkpoints.get('proposals_made')
                    if proposals is None:
                        stage('draft')
                        progress(29, 'Project selection: proposing role-specific projects')
                        # Grounded: the candidate's own facts only (suggested skills are a question until confirmed).
                        proposals = checkpoint('proposals_made', propose_projects(
                            facts, target, label, years,
                            model, proposal_progress,
                            avoid=[*(line for entry in facts['experience'] for line in entry['bullets']),
                                   *(line for lines in work.values() for line in lines)], grounded=False))
                checkpoints.update(draft=facts, questions=questions)
                # Every note with a reading, in one group: the ones used without asking (to keep the candidate's own words
                # instead) and the ones to choose. Nothing in it is required: a note left alone prints as typed.
                places = {line: entry['position'] or entry.get('company') or '' for entry in facts['experience']
                          for line in entry['bullets']}
                places.update({line: split_project(project)[0] for project in supplied_projects
                               for line in split_project(project)[2]})
                checkpoints['note_readings'] = [] if grounded else [
                    {'note': note, 'place': places.get(note, ''), 'readings': entry['readings'], 'use': entry.get('use') or ''}
                    for note, entry in readings.items() if note in places]
                if proposals:
                    checkpoints['proposals'] = proposals
                offer_certifications(facts)
                # Say exactly what was drafted and what is asked: "work lines" only when work lines were drafted.
                has = lambda field, drafted: any(q['field'] == field and bool(q.get('drafted')) == drafted for q in questions)
                titled = all(facts['experience'][q['entry']]['position'] for q in questions
                             if q['field'] == 'bullets' and q.get('drafted'))
                lines_drafted = any(q['field'] == 'bullets' and q.get('suggestions') for q in questions)
                drafted = [text for text, given in ((('work lines from your job titles and dates' if titled
                                                      else 'work lines from your employers and dates'), lines_drafted),
                                                    ('details for the lines you wrote', any(
                                                        not item.get('suggested') for q in questions for item in q.get('line_details') or [])),
                                                    ('skill suggestions', has('skills', True))) if given]
                if len(drafted) > 2:
                    drafted = [', '.join(drafted[:-1]), drafted[-1]]
                # A skills box already holding the candidate's skills is not asked for again: the review offers the
                # role's other skills to tick instead.
                stated = any(q['field'] == 'skills' and q.get('value') for q in questions)
                asked = [text for field, text in (('bullets', 'what you did in these jobs (or leave a job without '
                                                              'details)'), ('skills', 'your skills'))
                         if has(field, False) and not (field == 'skills' and stated)]
                offered = any(q['field'] == 'skills' and not q.get('drafted') and q.get('value') and q.get('suggestions')
                              for q in questions)
                choose = sum(bool(item['readings'] and not item['use']) for item in checkpoints['note_readings'])
                message = ' '.join(filter(None, [
                    f'AI drafted {" and ".join(drafted)} for {label}. Keep only what is true for you and edit anything.'
                    if drafted else '', 'Add ' + ' and '.join(asked) + '.' if asked else '',
                    (f'Choose how {choose} of your short notes should read, or keep your own words.' if choose else ''),
                    'Add any details you can verify for your projects.' if any(
                        q['field'] == 'project_details' and not q.get('suggestions') for q in questions) else '',
                    'Tick any other skills you have used.' if offered else '', 'Then confirm once.']))
                if proposals:
                    message += ' Suggested projects are drafts: include only those you built, and skip the others.'
                with closing(self.connection()) as db, db:
                    wait_for_confirmation(db, f'Review AI drafts for {intelligence["label"]}', message, 30)
                return
            progress(30, 'Candidate facts validated')
            progress(40, 'Role keywords and skill areas prepared')
            with closing(self.connection()) as db, db:  # History label for a job submitted before roles were recorded
                self._update(db, key, 'role=COALESCE(role,?)', (intelligence['label'],))
            # Tailor work and skills to the selected role. Every candidate project remains available to the resume.
            presented, left_out = present_for_role(facts, target, label, origin['bullets'], keep_own=grounded)
            # The candidate's notes as they read (resume_bot.readings): the reading used without asking, unless they kept their
            # words, or the one they chose. Read before the tailoring, so the Career Objective tells the work as it reads. The
            # final fact check verifies each reading against its note again.
            read = chosen_readings(readings, checkpoints.get('readings_chosen'))
            if grounded:
                read = {note: reading for note, reading in read.items() if readings[note].get('use') == reading}
            presented = with_readings(presented, read)
            tailored = checkpoints.get('objective_tailored')
            if tailored is None or Counter(tailored[0].get('projects') or []) != Counter(
                    with_readings({'experience': [], 'projects': supplied_projects}, read)['projects']):
                checkpoints.pop('ai_sections', None)
                profile, how = tailor_role(presented, label, years, intelligence, model,
                                           ranking_progress, summary_progress)
                tailored = checkpoint('objective_tailored', [profile, how])
            profile, how = tailored
            progress(55, 'Role-based summary, skills and evidence order prepared')
            if offer_projects:
                proposals = checkpoints.get('proposals_made')
                if proposals is None:
                    stage('draft')
                    progress(56, 'Project selection: proposing role-specific projects')
                    proposals = checkpoint('proposals_made', propose_projects(
                        facts, {'role': intelligence['role'], 'keywords': intelligence['terms']},
                        intelligence['label'], years, model, proposal_progress,
                        avoid=[line for entry in facts['experience'] for line in entry['bullets']], grounded=False))
                if proposals:
                    # Suggestions are never resume content until the candidate confirms them.
                    checkpoints['proposals'] = proposals
                    offer_certifications(facts)
                    with closing(self.connection()) as db, db:
                        wait_for_confirmation(db, 'Review suggested projects',
                                              f'{len(proposals)} suggested projects are drafts. Include only those you '
                                              'built, edited as needed, skip the others, then save.', 60)
                    return
            skip('draft', 'The verified facts did not require review drafts.')
            skip('confirmation', 'No additional confirmation was required.')
            confirmed = [] if supplied_projects else checkpoints.get('confirmed_projects') or []
            # Stored facts stay complete (a later resume for another role starts from them); the approval records
            # exactly the facts this role's resume presents, which the builder checks the PDF against.
            final_facts = {**facts, 'projects': [*(facts.get('projects') or []), *confirmed]}
            shown_facts = {**presented, 'projects': [*(presented.get('projects') or []), *confirmed]}
            profile = {**profile, 'projects': [*(profile.get('projects') or []), *confirmed]}
            for holder in (final_facts, shown_facts, profile):
                if not holder['projects']:
                    holder.pop('projects')
            # Technical Skills lists every role technology the confirmed work lines and projects use, so the
            # summary, skills, experience and projects tell one consistent story.
            # Skills the candidate's own facts never name are candidate-confirmed, not verified from the source:
            # those added in the skills review, and those only reviewer-confirmed AI drafts (work lines, suggested
            # projects) use. The candidate's own facts: their skills, their own work lines and supplied projects.
            confirmed_skills = list((origin or {}).get('confirmed_skills') or [])
            ai_lines = set((origin or {}).get('confirmed_lines') or [])  # AI suggestions the candidate ticked
            detailed = (origin or {}).get('detailed') or {}  # their own line with ticked details -> their line as written
            own_text = skill_evidence({
                **facts, 'skills': [s for s in facts['skills'] if s.casefold() not in
                                    {c.casefold() for c in confirmed_skills}],
                'projects': [without_points(project, ai_lines, detailed) for project in supplied_projects or []],
                'experience': [{**entry, 'bullets': [detailed.get(line, line) for line in entry['bullets'] if line in detailed
                                                     or line in origin['bullets'] and line not in ai_lines]}
                               for entry in facts['experience']]})
            # AI text whose claims were never confirmed stops here, before anything is written from it, and the candidate
            # is told. Every later step is judged by the same record, last of all right before the PDF (resume_bot.factcheck).
            from resume_bot import factcheck
            record = factcheck.record_of(facts, origin, own_text, confirmed_skills, confirmed, read={
                reading: {'note': note, 'chosen': note in (checkpoints.get('readings_chosen') or {}), 'role': label}
                for note, reading in read.items()})
            record['years'] = years  # stated by the candidate: "with 5 years of experience" in the objective
            profile, held_back = factcheck.confirmed_only(profile, record)
            # A ticked line that tells several of their notes prints in the place of those notes, never beside them.
            from resume_bot.ai_sections import join_project, told_by_ticked
            for entry in profile['experience']:
                entry['bullets'] = told_by_ticked(entry['bullets'], ai_lines, read, detailed)
            for index, project in enumerate(profile.get('projects') or []):
                name, stack, points = split_project(project)
                if any(point in ai_lines for point in points):
                    profile['projects'][index] = join_project(name, stack, told_by_ticked(points, ai_lines, read, detailed))
            extra = work_skills(profile, target)
            confirmed_skills += [s for s in extra if unsupported_skills([s], own_text)
                                 and s.casefold() not in {c.casefold() for c in confirmed_skills}]
            if extra:
                for holder in (final_facts, shown_facts, profile):
                    have = {s.casefold() for s in holder.get('skills', [])}
                    holder['skills'] = [*holder.get('skills', []), *(s for s in extra if s.casefold() not in have)]
                profile['skill_groups'] = skill_groups(profile['skills'], ROLES.get(intelligence['role'], {}))
            # Ollama writes every section of the role resume from these verified facts: the Career Objective, the
            # Technical Skills categories, each job's lines (rewritten, duplicates merged), the project points and
            # the education wording. Python accepts a section only when it adds no fact, loses none and repeats
            # nothing; otherwise that section keeps its verified text (resume_bot.ai_sections). The watcher checks
            # the rewrite and the approved project inventory without AI.
            from resume_bot.ai_sections import write_sections
            sources = {**shown_facts, 'skills': list(profile.get('skills') or []),
                       'experience': [dict(job, bullets=list(job['bullets'])) for job in profile['experience']],
                       **({'projects': list(profile['projects'])} if profile.get('projects') else {}),
                       'education': [dict(entry) for entry in profile['education']]}
            written = checkpoints.get('ai_sections')
            if written is None:
                progress(58, 'AI resume writing: every section with Ollama')
                # The Career Objective was written for the person in tailor_role (resume_bot.objective, approval 11), under
                # its own check. Do not ask a second model for free prose: write_sections leaves it as it is.
                written = checkpoint('ai_sections', list(write_sections(
                    profile, ROLES.get(intelligence['role'], {}), label, model, objective=None,
                    on_progress=lambda part, metrics: progress(60, f'AI resume writing: {part}'))))
            profile, writing = written
            record['skills'] = list(confirmed_skills)
            profile, sources, reworded = factcheck.settle(profile, sources, record, label)
            held_back += reworded
            if not profile.get('summary'):
                # A Career Objective the final check held back: the approved role-wide one, never none.
                from resume_bot.objective import role_wide
                profile = {**profile, 'summary': role_wide(profile, label, years, intelligence.get('jd_strengths'))}
                how = 'composed'
            failed = ''
            try:
                factcheck.seal(profile, sources, record, label)
            except factcheck.Unconfirmed as error:
                failed = str(error)
            # Nothing of the AI's prints then: the candidate's own words do. So too when the AI wording is what would stop the
            # resume below, such as a line told twice.
            repeated = '' if failed else '; '.join(content_problems(profile, label))
            if failed or repeated:
                plain = factcheck.own_words(profile, sources, record)
                if failed or not content_problems(plain[0], label):
                    profile, sources = plain
                    held_back.append({'where': 'Resume', 'line': 'the AI wording', 'claims': [failed or repeated]})
            writing['held_back'] = held_back
            shown_facts = {**sources, 'skills': list(profile.get('skills') or []),
                           'experience': [dict(job) for job in profile['experience']],
                           **({'projects': list(profile['projects'])} if profile.get('projects') else {}),
                           'education': [dict(entry) for entry in profile['education']]}
            profile, how = final_objective(profile, shown_facts, sources, record, label, years, how,
                                           intelligence.get('jd_strengths'))
            skip('certifications', 'No document evidence to check. Any credentials were candidate-attested.')
            stage('ai_verify')
            problems = content_problems(profile, label)
            if problems:
                # Never marked verified: the candidate sees exactly what failed.
                raise ValueError('Content validation failed: ' + '; '.join(problems) + '.')
            packet, claims = verified_request(
                profile, role, years, intelligence, confirmed_skills,
                own_lines=[[detailed.get(line, line) for line in entry['bullets'] if line in detailed or line not in ai_lines]
                           for entry in sources['experience']] if ai_lines else None)
            stage('handoff')
            progress(65, 'Projects confirmed; facts and claims verified')
            source_kind = request.get('extension', 'attested form')
            if 'documents' in request:
                source_kind = 'documents'
            elif request.get('regenerated_from'):
                source_kind = 'regenerated'
            approval = {'operation': job['id'], 'approved_by': job['owner'], 'claims': claims, 'ai_model': model.model,
                        'project_names': [split_project(p)[0] for p in packet['profile'].get('projects', [])],
                        'market_sources': intelligence['sources'],
                        'automation': {'v': 11, 'record': record, 'consent': request['consent'], 'submission_sha256': job['id'],
                                       'source_kind': source_kind,
                                       'source_sha256': hashlib.sha256(
                                           (source if isinstance(source, str) else
                                            json.dumps(source, sort_keys=True)).encode()).hexdigest(),
                                       'facts': shown_facts, 'sources': sources, 'writing': writing,
                                       'confirmed_skills': [s for s in confirmed_skills if s in profile['skills']],
                                       'supplied_projects': supplied_projects,
                                       'summary': 'ai' if writing['sections'].get('summary', {}).get('by') == 'ollama'
                                       else how, 'confirmed_projects': confirmed}}
            packet['target']['automation_owner'] = job['owner']
            packet['target']['automation_id'] = job['id']
            packet['target']['complete_sections'] = True
            notes = json.loads(job['notice'] or '[]')
            if left_out:
                notes.append(f'Not shown on this {label} resume ({len(left_out)}): ' + '; '.join(left_out[:4])
                             + ('; and more.' if len(left_out) > 4 else '.') + ' Your facts are kept for other roles.')
            notes += factcheck.told(held_back)
            execution.finish(publish=False)
            with closing(self.connection()) as db, db:
                # The build request is published inside the transaction that ends the preparation: a cancellation
                # comes before both (nothing is built) or after both (it is refused), never between them.
                db.execute('BEGIN IMMEDIATE')
                self._update(db, key, 'updated=?', (updated(),))
                match = self.workspace.enqueue(json.dumps(packet).encode(), approval=approval)
                self._update(db, key, "status='handed_off',stage='Waiting for the resume builder',percent=65,"
                                      "payload=NULL,checkpoints='{}',error=NULL,updated=?,job=?,facts=?,notice=?,"
                                      'execution=?',
                             (updated(), match['name'], json.dumps(final_facts), json.dumps(notes),
                              json.dumps(execution.events)))
        except NeedsInput as gap:
            # Keep the submission and everything already done; ask only for what the resume lacks.
            checkpoints.update(draft=gap.draft, questions=gap.questions, extraction=EXTRACTION_VERSION)
            if 'documents' in request and any(question.get('field') == 'source_text' for question in gap.questions):
                checkpoints['document_intake'] = True
            with closing(self.connection()) as db, db:
                execution.finish('needs_input', 'The submitted evidence requires clarification.', publish=False)
                wait_for_confirmation(db, 'Needs your input', str(gap), None)
        except (OllamaError, OSError, sqlite3.Error) as error:
            # Temporary: keep the submission and every checkpoint, so the retry resumes where it stopped.
            count = job['attempts'] + 1
            available = count < RETRY_LIMIT
            execution.finish('retrying' if available else 'failed',
                             'A temporary Ollama or storage problem interrupted preparation.', publish=False)
            with closing(self.connection()) as db, db:
                self._update(db, key, 'status=?,stage=?,error=?,attempts=?,next_retry=?,updated=?,execution=?',
                             ('retrying' if available else 'blocked',
                              'Retrying automatically' if available else 'Needs operator attention',
                              str(error) if isinstance(error, OllamaUnavailableError) else
                              'A temporary Ollama or storage problem interrupted preparation.' if available else
                              'Ollama or local storage needs attention.',
                              count, updated() + min(3600, 30 * 2 ** count) if available else 0, updated(),
                              json.dumps(execution.events)))
        except ValueError as error:
            # The resume itself lacks mandatory facts, or its content failed validation: say exactly what, and stop.
            # Never stay "in progress", and never reach 100%.
            execution.finish('failed', str(error), publish=False)
            label = 'Content validation failed' if str(error).startswith('Content validation failed') else 'Needs your input'
            with closing(self.connection()) as db, db:
                self._update(db, key, "status='blocked',stage=?,error=?,payload=NULL,checkpoints='{}',updated=?,"
                                      'execution=?', (label, str(error), updated(), json.dumps(execution.events)))
        except Exception:
            execution.finish('failed', 'Unexpected preparation failure. Contact the ResumeOps operator.', publish=False)
            logging.getLogger('resumeops.automation').exception('Unexpected preparation failure for %s', job['id'][:12])
            with closing(self.connection()) as db, db:
                self._update(db, key, "status='blocked',stage='Needs operator attention',error=?,payload=NULL,"
                                      "checkpoints='{}',updated=?,execution=?",
                             ('Unexpected preparation failure. Contact the ResumeOps operator.', updated(),
                              json.dumps(execution.events)))
