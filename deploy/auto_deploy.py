r"""ResumeOps release pipeline: deploys one staged, merged commit on the RTX laptop (AGENTS.md, "Ship a change").

Installed by deploy\Install-ResumeOpsAutoDeploy.ps1 into C:\Users\codet\ResumeOpsDashboard\deploy, where the
scheduled task "ResumeOps Auto Deploy" runs it every minute. stage.py puts one release in pending\; this script takes
it, logs every step to logs\<short sha>-<time>.log and ends that log with one RESULT line.

  1. Preflight (changes nothing): the commit is the squash merge of the named pull request and is on origin/main;
     the project root has no edits to tracked files and its commit is an ancestor of this one; the live
     dashboard_supervisor.py and both Python environments already match the commit; dashboard-config.json has every
     required setting (`dashboard_supervisor.py config`: operator accounts, the automated homepage) and the running
     supervisor started with it; the watcher is online and runs the project root's resume_bot.
  2. CI: waits for the six GitHub checks on that exact commit. Any failure stops here.
  3. Backup: runs the "ResumeOps Data Backup" task and reads the new snapshot back with the repository key.
  4. Release: exports the commit, builds releases\live-<short sha> from its dashboard\ folder and verifies it on port
     18765 against the commit's own resume_bot (dashboard_supervisor.py verify). When the commit changes neither
     dashboard\ nor resume_bot\ (docs, tests, CI, this pipeline), the running release already has its exact files:
     it is verified the same way and kept, so nothing restarts.
  5. Cutover: checks the project root out at the commit (detached, as the laptop runs), selects the release (the
     supervisor promotes it after its health checks) and, when any resume_bot file changed, restarts the watcher
     between jobs so the dashboard and the watcher run the same code.
  6. Smoke checks, then the acceptance: two live AI-to-PDF jobs on the fictional candidates the commit ships
     (examples\sample_candidate.json, tests\fixtures\java_backend_fictional.json), never on candidate data.
  Any failure from step 5 on rolls the project root, the release and the watcher back to what ran before.

Candidate data is never changed, deleted or restored. The only things this changes are the project root's tracked
code (git checkout, which refuses to overwrite untracked or modified files; no branch is moved), releases\, the
release selection (through dashboard_supervisor.py), the watcher's restart marker and this folder. No process is
stopped from here: the dashboard runs in the supervisor's own logon session, which a normal account cannot touch, so
every dashboard restart, including the one a rollback needs after the supervisor refused the new release while the new
resume_bot was on disk, goes through the supervisor's control file (see restart_dashboard).
"""
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import traceback
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
REPOSITORY = 'codetrust2025-spec/resumeops'
SHA = re.compile(r'[0-9a-f]{40}')
SNAPSHOT = re.compile(r'[0-9a-f]{8,64}')
# The six jobs of .github/workflows/checks.yml; tests/test_auto_deploy.py keeps this list in step with the workflow.
REQUIRED_CHECKS = ('image', 'checks (unit-a)', 'checks (unit-b)', 'checks (live)', 'checks (browser)',
                   'windows-scripts')
VERIFY_PORT = 18765
BACKUP_TASK = 'ResumeOps Data Backup'
# Fictional candidates (example.com addresses) from the deployed commit itself.
ACCEPTANCE_INPUTS = ('examples/sample_candidate.json', 'tests/fixtures/java_backend_fictional.json')
RESTART_MARKER = Path('inbox') / '.resume-bot-restart'  # resume_bot.pipeline.RESTART_FILE in the watcher's inbox
HEALTH = Path('inbox') / '.resume-bot-health.json'
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)  # the task runs pythonw: no console may flash up
MINUTE = 60


class Failed(Exception):
    """A step failed. The message names the step and the reason, never candidate content."""


class Before:
    """What ran before the cutover, and so what a rollback returns to. ``watcher`` is the watcher process's start time
    (its heartbeat's ``started``): a different one later means the watcher restarted."""

    def __init__(self, head, release, code, branch='', watcher=None):
        self.head, self.release, self.code, self.branch, self.watcher = head, release, code, branch, watcher


# Every history\<log>.json record has these fields (None when they do not apply):
#   sha, pr, staged_at             from stage.py
#   started_at, finished_at        this run (an interrupted record keeps the interrupted run's started_at)
#   duration_seconds               finished_at - started_at (None when rejected or interrupted)
#   status                         deployed | already_deployed | failed_before_cutover | rolled_back |
#                                  rollback_incomplete | interrupted | rejected
#   result, log                    the log's RESULT text and the log file
#   release                        the release that runs after this run: live-<short sha>, or the running release
#                                  kept as it is when the commit changes neither dashboard\ nor resume_bot\
#   previous_release/_commit       what ran before the cutover (what a rollback returns to)
#   failure                        why the run failed, as logged
#   rollback                       {to_release, to_commit, restarted_as, error}: error None when the rollback completed;
#                                  restarted_as the alias the dashboard was restarted under (see restart_dashboard)
#   dashboard_restarted            the supervisor was asked to switch the dashboard process (False: it kept running)
#   watcher_restarted              the watcher process is not the one that ran before (False: it kept running)
#   interrupted_log                the log of the run an interrupted record reports
HISTORY_FIELDS = ('sha', 'pr', 'staged_at', 'started_at', 'finished_at', 'duration_seconds', 'status', 'result', 'log',
                  'release', 'previous_release', 'previous_commit', 'failure', 'rollback', 'dashboard_restarted',
                  'watcher_restarted', 'interrupted_log')
RESTART_SUFFIX = '.restart'  # releases\<release>.restart: the same files under a second name (see restart_dashboard)
SUPERVISOR_HELP = ('if the supervisor is stopped or hung, an administrator restarts the "ResumeOps Dashboard" task '
                   '(elevated PowerShell: Install-ResumeOpsBoot.ps1 -Start)')


def describe(error):
    return str(error) if isinstance(error, Failed) else f'{type(error).__name__}: {error}'


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, value):
    path = Path(path)
    fd, temporary = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, indent=2)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def code_fingerprint(folder):
    """Git blob ids (LF-normalised) of a resume_bot folder's modules: what the watcher reports as its code
    (resume_bot.pipeline.CODE) and dashboard_supervisor.code_fingerprint computes."""
    out = {}
    for path in sorted(Path(folder).glob('*.py')):
        data = path.read_bytes().replace(b'\r\n', b'\n')
        out[path.name] = hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()
    return out


def tree_files(folder):
    """Relative path -> bytes of every file under ``folder``, without Python caches."""
    folder = Path(folder)
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in sorted(folder.rglob('*'))
            if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc'}


def tail(result, size=400):
    """The end of a command's output on one line, for the log."""
    text = ''.join(part for part in (result.stdout, result.stderr) if isinstance(part, str))
    return ' '.join(text.split())[-size:] or f'exit code {result.returncode}'


def last_json_object(text):
    """The last top-level JSON object printed (`python -m resume_bot run` prints its report last)."""
    starts = [match.start() for match in re.finditer(r'(?m)^\{', text)]
    for start in reversed(starts):
        try:
            return json.loads(text[start:])
        except ValueError:
            continue
    raise ValueError('no JSON report')


def same_path(a, b):
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


class Pipeline:
    ci_timeout = 90 * MINUTE
    backup_timeout = 45 * MINUTE
    promote_timeout = 3 * MINUTE
    watcher_timeout = 60 * MINUTE
    acceptance_timeout = 40 * MINUTE
    poll = 10

    def __init__(self, deploy, log):
        self.deploy = Path(deploy)
        self.home = self.deploy.parent  # C:\Users\codet\ResumeOpsDashboard
        self.log_path = Path(log)
        self.config = read_json(self.home / 'dashboard-config.json')
        self.project = Path(self.config['project_root'])
        self.releases = self.home / 'releases'
        self.backup_home = Path(os.environ.get('RESUMEOPS_BACKUP_HOME') or Path.home() / 'ResumeOpsBackup')
        self.dashboard_python = self.home / '.venv' / 'Scripts' / 'python.exe'
        self.project_python = self.project / '.venv' / 'Scripts' / 'python.exe'
        self.cut = False  # set before the first change to production
        self.selected = False  # set before the new release is selected
        # For the history record: see record().
        self.status = self.release = self.failure = self.before = self.rolled_back = None
        self.dashboard_restarted = False
        self.bot_changed = False  # some resume_bot file differs between the running commit and this one

    # ---- the pipeline -------------------------------------------------------------------------------------------

    def run(self, sha, pr):
        """Deploy ``sha``; returns the RESULT text."""
        name = 'live-' + sha[:7]
        self.say(f'Deploying {sha} (pull request #{pr}) as {name}')
        self.release = name
        before = None
        try:
            before = self.preflight(sha, pr, name)
            if before is None:
                self.status = 'already_deployed'
                return 'already deployed'
            self.before = before
            self.wait_for_ci(sha)
            self.backup()
            source = self.export(sha)
            self.bot_changed = self.changed(before.head, sha, 'resume_bot')
            name = self.build(sha, name, source, before, self.bot_changed)
            self.release = name
            self.verify(name, source)
            code = code_fingerprint(source / 'resume_bot')
            self.cutover(sha, name, before, code, self.bot_changed)
            self.smoke(name, code)
            self.acceptance(sha)
        except Exception as error:  # noqa: BLE001 - every failure is reported, and after the cutover rolled back
            self.report(error)
            self.failure = describe(error)
            if not self.cut:
                self.status = 'failed_before_cutover'
                return 'failed before cutover; production unchanged'
            self.rolled_back = {'to_release': before.release, 'to_commit': before.head, 'restarted_as': None,
                                'error': None}
            try:
                self.rollback(before)
            except Exception as again:  # noqa: BLE001
                self.report(again)
                self.rolled_back['error'] = describe(again)
                self.status = 'rollback_incomplete'
                return 'FAILED and the rollback is incomplete: operator action needed (see this log)'
            self.status = 'rolled_back'
            alias = self.rolled_back['restarted_as']
            return f'rolled back to {before.release}' + (f' (its files run as {alias})' if alias else '')
        self.status = 'deployed'
        return 'deployed'

    def record(self):
        """This run's part of its history record (HISTORY_FIELDS)."""
        watcher = None
        if self.before and self.before.watcher is not None:
            try:  # observed, not assumed: is the watcher still the process that ran before?
                watcher = float(self.watcher_health().get('started') or 0) != self.before.watcher
            except (OSError, ValueError):
                pass
        return {'status': self.status, 'release': self.release, 'failure': self.failure,
                'previous_release': self.before.release if self.before else None,
                'previous_commit': self.before.head if self.before else None, 'rollback': self.rolled_back,
                'dashboard_restarted': self.dashboard_restarted, 'watcher_restarted': watcher}

    def preflight(self, sha, pr, name):
        state = self.release_state()
        if state.get('pending'):
            raise Failed(f'release-state.json already has a pending release ({state["pending"]})')
        self.git('fetch', '--quiet', 'origin', 'main')
        if self.git('cat-file', '-t', sha, check=False) != 'commit':
            raise Failed(f'{sha} is not a commit in the project repository')
        if not self.ancestor(sha, 'origin/main'):
            raise Failed(f'{sha[:7]} is not on origin/main: stage only merged commits')
        branch = self.git('symbolic-ref', '--quiet', '--short', 'HEAD', check=False)  # '' when detached, as it runs
        head = self.git('rev-parse', 'HEAD')
        if not self.ancestor(head, sha):
            raise Failed(f'The project root ({head[:7]}) is not an ancestor of {sha[:7]}: only newer commits deploy '
                         '(undo a release with a revert pull request)')
        if self.git('status', '--porcelain', '--untracked-files=no'):
            raise Failed('The project root has uncommitted changes to tracked files')
        if head == sha and state.get('active') == name:
            self.say(f'{name} is already active and the project root is at {sha[:7]}; nothing to do')
            return None
        pull = self.github(f'pulls/{pr}')
        if not pull.get('merged') or pull.get('merge_commit_sha') != sha:
            raise Failed(f'Pull request #{pr} was not merged as {sha[:7]}')
        live = (self.home / 'dashboard_supervisor.py').read_text(encoding='utf-8').replace('\r\n', '\n')
        if self.git('show', f'{sha}:dashboard_supervisor.py', strip=False).replace('\r\n', '\n') != live:
            raise Failed('dashboard_supervisor.py changes in this commit: copy it to the dashboard folder and run '
                         'Install-ResumeOpsBoot.ps1 -Start as administrator first, then stage again')
        # Every required setting (operator_accounts, the automated homepage...) and a supervisor that runs with the
        # file as it is now. The 3 Dec 2026 reset left a dashboard-config.json without them, and every deploy passed.
        result = self.supervisor('config', timeout=MINUTE)
        if result.returncode:
            raise Failed(f'The production configuration is incomplete or not in use: {tail(result)}')
        requirements = self.git('show', f'{sha}:requirements.txt', strip=False)
        for python in (self.dashboard_python, self.project_python):
            result = self.requirements_check(python, requirements)
            if result.returncode:
                raise Failed(f'{python} does not satisfy the commit\'s requirements.txt: {tail(result)}')
        code = code_fingerprint(self.project / 'resume_bot')
        health = self.fresh_health()
        if health.get('code') != code:
            raise Failed('The watcher does not run the project root\'s resume_bot code; let it restart first')
        self.say(f'Preflight passed: #{pr} merged as {sha[:7]} on origin/main; the project root moves forward '
                 f'from {head[:7]}; supervisor and Python packages match; the watcher is online')
        return Before(head, state['active'], code, branch, float(health.get('started') or 0))

    def wait_for_ci(self, sha):
        deadline = self.now() + self.ci_timeout
        reported = None
        while True:
            try:
                runs = self.github(f'commits/{sha}/check-runs?per_page=100').get('check_runs', [])
            except Exception as error:  # noqa: BLE001 - GitHub or the network may be down for a moment
                runs = None
                self.say(f'GitHub is unavailable ({type(error).__name__}); retrying')
            if runs is not None:
                latest = {}
                for run in runs:  # a re-run job is a newer check run with the same name
                    check = run.get('name')
                    if check in REQUIRED_CHECKS and run.get('head_sha', sha) == sha and (
                            check not in latest or run.get('id', 0) > latest[check].get('id', 0)):
                        latest[check] = run
                failed = sorted(f'{check} ({run.get("conclusion")})' for check, run in latest.items()
                                if run.get('status') == 'completed' and run.get('conclusion') != 'success')
                if failed:
                    raise Failed('CI failed on this commit: ' + ', '.join(failed))
                waiting = [check for check in REQUIRED_CHECKS if latest.get(check, {}).get('status') != 'completed']
                if not waiting:
                    self.say(f'CI passed: all {len(REQUIRED_CHECKS)} checks succeeded on {sha}')
                    return
                if waiting != reported:
                    self.say('Waiting for CI: ' + ', '.join(waiting))
                    reported = waiting
            if self.now() >= deadline:
                raise Failed(f'CI did not finish within {self.ci_timeout // MINUTE} minutes')
            self.sleep(30)

    def backup(self):
        requested = self.now()
        try:
            before = self.backup_status()
        except (OSError, ValueError):
            before = {}
        result = self.start_backup()
        if result.returncode:
            raise Failed(f'Could not start the "{BACKUP_TASK}" task: {tail(result)}')
        self.say(f'Backup started (scheduled task "{BACKUP_TASK}")')
        deadline = requested + self.backup_timeout
        while True:
            self.sleep(self.poll)
            try:
                status = self.backup_status()
            except (OSError, ValueError):  # being rewritten
                continue
            if float(status.get('last_success') or 0) > requested:
                break
            if status.get('last_error') and status.get('last_error') != before.get('last_error'):
                raise Failed(f'The backup failed: {status["last_error"]}')
            if self.now() >= deadline:
                raise Failed(f'The backup did not finish within {self.backup_timeout // MINUTE} minutes')
        snapshot = str(status.get('snapshot') or '')
        if not SNAPSHOT.fullmatch(snapshot):
            raise Failed('The backup reported no snapshot id')
        self.verify_backup(snapshot)

    def verify_backup(self, snapshot):
        """Read the snapshot back with the repository key: it covers the project root and holds as many files and
        database copies as the backup run reported."""
        log = self.backup_home / 'logs' / 'backup.log'
        lines = [line for line in log.read_text(encoding='utf-8', errors='replace').splitlines()
                 if f'backup ok snapshot={snapshot} ' in line]
        if not lines:
            raise Failed(f'backup.log has no success line for snapshot {snapshot}')
        fields = dict(re.findall(r'(\w+)=(\S+)', lines[-1]))
        databases, files = int(fields['sqlite']), int(fields['total_files'])
        listed = self.restic('snapshots', snapshot)
        try:
            snapshots = json.loads(listed.stdout[listed.stdout.index('['):]) if not listed.returncode else None
        except ValueError:
            snapshots = None
        if not snapshots or len(snapshots) != 1:
            raise Failed(f'Snapshot {snapshot} could not be read back with the repository key: {tail(listed)}')
        if not any(same_path(path, self.project) for path in snapshots[0].get('paths', [])):
            raise Failed(f'Snapshot {snapshot} does not cover the project root')
        tree = self.restic('ls', snapshot)
        if tree.returncode:
            raise Failed(f'The files of snapshot {snapshot} could not be listed: {tail(tree)}')
        nodes = []
        for line in tree.stdout.splitlines():
            if line.startswith('{'):
                node = json.loads(line)
                if node.get('struct_type') == 'node' and node.get('type') == 'file':
                    nodes.append(node)
        copies = sum(node.get('name', '').endswith('.sqlite3.bak') for node in nodes)
        if len(nodes) != files or copies != databases:
            raise Failed(f'Snapshot {snapshot} holds {len(nodes)} files and {copies} database copies; the backup '
                         f'reported {files} and {databases}')
        self.say(f'Backup {snapshot} verified: read back with the repository key, {files} files and {databases} '
                 'database copies')

    def export(self, sha):
        """The whole commit, as git archive writes it, in work\\<short sha>\\source."""
        source = self.deploy / 'work' / sha[:7] / 'source'
        if source.exists():
            shutil.rmtree(source)
        source.mkdir(parents=True)
        archive = self.git('archive', '--format=tar', sha, binary=True)
        with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
            bundle.extractall(source, filter='data')
        return source

    def changed(self, old, new, path):
        """True when ``path`` differs between two commits (every file, as git compares them)."""
        result = self.command(['git', '-C', str(self.project), 'diff', '--quiet', old, new, '--', path])
        if result.returncode not in (0, 1):
            raise Failed(f'git diff failed: {tail(result)}')
        return result.returncode == 1

    def build(self, sha, name, source, before, bot_changed):
        """The release to run: ``before.release`` itself when the commit changes neither its files nor resume_bot
        (nothing that runs changes, so nothing restarts), else releases\\<name> built from the commit."""
        built = source / 'dashboard'
        files = tree_files(built)
        if not bot_changed and tree_files(self.releases / before.release) == files:
            self.say(f'{sha[:7]} changes neither dashboard\\ nor resume_bot\\: {before.release} already has its exact '
                     f'files ({len(files)}), so it keeps running and nothing restarts')
            return before.release
        folder = self.releases / name
        if folder.exists():
            if tree_files(folder) != files:
                raise Failed(f'releases\\{name} already exists with different files; it was left untouched')
            self.say(f'releases\\{name} already exists with the same files; reusing it')
            return name
        self.copy_release(built, name)
        self.say(f'Built releases\\{name} from the commit\'s dashboard folder ({len(files)} files)')
        return name

    def copy_release(self, folder, name):
        partial = self.releases / f'.{name}.partial'  # not a valid release name, so it can never be selected
        if partial.exists():
            shutil.rmtree(partial)
        shutil.copytree(folder, partial, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        os.replace(partial, self.releases / name)

    def verify(self, name, source):
        # The release runs against the commit's resume_bot here, not the project root's (still the old code).
        env = dict(os.environ, RESUMEOPS_CODE_ROOT=str(source))
        result = self.supervisor('verify', name, '--port', str(VERIFY_PORT), env=env, timeout=4 * MINUTE)
        if result.returncode:
            raise Failed(f'{name} failed its preflight on port {VERIFY_PORT}: {tail(result)}')
        self.say(f'{name} passed the supervisor\'s health checks on port {VERIFY_PORT}')

    def cutover(self, sha, name, before, code, bot_changed):
        self.cut = True
        # Detached at the exact commit, as the laptop runs: no branch moves, and git refuses rather than overwrite an
        # untracked or modified file.
        self.git('checkout', '--quiet', '--detach', sha)
        if code_fingerprint(self.project / 'resume_bot') != code:
            raise Failed('The project root\'s resume_bot differs from the commit after the checkout')
        self.say(f'Cutover: project root checked out at {sha[:7]} (was {before.head[:7]})')
        # Any resume_bot file (roles.json too), not only its modules: the watcher reads them all.
        marked = self.request_watcher_restart() if bot_changed else None
        if self.release_state().get('active') != name:
            self.selected = True  # from here on the dashboard may restart on the new code
            self.select(name)
        else:
            self.say(f'{name} stays active; the dashboard keeps running')
        if bot_changed:
            self.wait_for_watcher(code, marked)
        else:
            self.say('resume_bot is unchanged; the watcher keeps running')

    def smoke(self, name, code):
        result = self.supervisor('check', timeout=2 * MINUTE)
        if result.returncode:
            raise Failed(f'Smoke local_dashboard failed: {tail(result)}')
        self.say('Smoke local_dashboard: PASS (the automated dashboard at /, pages, assets, status API, the origin JWT '
                 'gate and the configuration in use on port 8765)')
        state = self.release_state()
        if state.get('active') != name or state.get('pending'):
            raise Failed(f'Smoke release_state failed: {state}')
        self.say(f'Smoke release_state: PASS ({name} active, rollback release {state.get("previous")})')
        if self.fresh_health().get('code') != code:
            raise Failed('Smoke watcher_code failed: the watcher does not run the deployed resume_bot')
        self.say('Smoke watcher_code: PASS (the watcher and the dashboard run the deployed resume_bot)')
        self.check_public_gate()
        self.say('Smoke authenticated_https_session: BLOCKED by design (this pipeline holds no Cloudflare Access '
                 'credentials): verify the signed-in site in the operator\'s browser')

    def check_public_gate(self):
        url = self.config['web_url']
        problem = 'no answer'
        for attempt in range(3):
            if attempt:
                self.sleep(10)
            try:
                status, location = self.public_gate(url)
            except OSError as error:
                problem = type(error).__name__
                continue
            host = urlsplit(location or '').hostname or ''
            if status in (401, 403) or (status in (301, 302, 303, 307) and host.endswith('.cloudflareaccess.com')):
                self.say(f'Smoke public_access_gate: PASS ({url} without credentials -> HTTP {status} {host})'.rstrip())
                return
            if status == 200:
                raise Failed(f'Smoke public_access_gate failed: {url} answered 200 without Cloudflare Access')
            problem = f'HTTP {status} {host}'.rstrip()
        raise Failed(f'Smoke public_access_gate failed: {problem}')

    def acceptance(self, sha):
        model = self.config['model']
        for number, relative in enumerate(ACCEPTANCE_INPUTS, 1):
            source = self.project / relative
            output = self.deploy / 'work' / sha[:7] / 'acceptance' / str(number)
            if output.exists():
                shutil.rmtree(output)
            output.mkdir(parents=True)
            started = self.now()
            result = self.acceptance_job(source, output)
            if result.returncode:
                raise Failed(f'Acceptance job {number} ({relative}) failed: {tail(result)}')
            try:
                report = last_json_object(result.stdout)
            except ValueError:
                raise Failed(f'Acceptance job {number} ({relative}) printed no report') from None
            pdf = Path(report.get('output') or '') / 'resume.pdf'
            checks = report.get('pdf_checks') or {}
            problems = [problem for problem, bad in (
                ('another model answered', report.get('model') != model),
                ('the source changed', report.get('source_sha256') != hashlib.sha256(source.read_bytes()).hexdigest()),
                ('required facts are missing from the PDF', checks.get('required_facts_present') is not True),
                ('no PDF was written', not pdf.is_file() or output.resolve() not in pdf.resolve().parents),
            ) if bad]
            if problems:
                raise Failed(f'Acceptance job {number} ({relative}): ' + '; '.join(problems))
            self.say(f'Acceptance {number}/{len(ACCEPTANCE_INPUTS)}: PASS ({relative}: live {model} -> '
                     f'{checks.get("pages")}-page PDF with every required fact, '
                     f'{(self.now() - started) / MINUTE:.1f} min)')

    def rollback(self, before):
        self.say(f'Rolling back to {before.release} at {before.head[:7]}')
        # Code first: the previous release imports resume_bot from the project root when it starts.
        self.git('checkout', '--quiet', *([before.branch] if before.branch else ['--detach', before.head]))
        if self.git('rev-parse', 'HEAD') != before.head:
            raise Failed(f'The project root is not back at {before.head[:7]}')
        if code_fingerprint(self.project / 'resume_bot') != before.code:
            raise Failed('The project root\'s resume_bot does not match the previous code after the checkout')
        self.say(f'Project root back at {before.head[:7]}' + (f' (branch {before.branch})' if before.branch else ''))
        state = self.release_state()
        deadline = self.now() + self.promote_timeout
        while state.get('pending'):  # the supervisor is still promoting or refusing the new release
            if self.now() >= deadline:
                raise Failed(f'The supervisor still has {state["pending"]} pending')
            self.sleep(5)
            state = self.release_state()
        if state.get('active') != before.release:
            self.select(before.release)
            self.say(f'Release {before.release} is active')
        elif self.selected and self.bot_changed:
            # The supervisor refused the new release (or gave up on it) and started the previous one again while the
            # new resume_bot was on disk, so that process may hold the new code: restart it on the code just restored.
            self.rolled_back['restarted_as'] = self.restart_dashboard(state['active'])
        elif self.selected:
            self.say(f'Release {before.release} is active again (it restarted on the same resume_bot)')
        else:
            self.say(f'Release {before.release} is active; it never stopped')
        marker = self.project / RESTART_MARKER
        health = self.fresh_health()
        if (health.get('code') == before.code and float(health.get('started') or 0) == before.watcher
                and not health.get('restarting')):
            marker.unlink(missing_ok=True)  # the watcher never restarted: it still runs the previous code
            self.say('The watcher never restarted: it still runs the previous code')
        else:
            self.wait_for_watcher(before.code, self.request_watcher_restart())
        result = self.supervisor('check', timeout=2 * MINUTE)
        if result.returncode:
            raise Failed(f'Smoke local_dashboard failed after the rollback: {tail(result)}')
        self.say('Smoke local_dashboard after the rollback: PASS')

    # ---- steps shared by the cutover and the rollback ----------------------------------------------------------------

    def select(self, name):
        self.dashboard_restarted = True  # the supervisor stops the running dashboard as soon as it sees the request
        result = self.supervisor('select', name, timeout=MINUTE)
        if result.returncode:
            raise Failed(f'dashboard_supervisor.py select {name} failed: {tail(result)}')
        deadline = self.now() + self.promote_timeout
        while True:
            self.sleep(5)
            state = self.release_state()
            if not state.get('pending'):
                if state.get('active') == name:
                    self.say(f'The supervisor promoted {name} after its health checks')
                    return
                raise Failed(f'The supervisor could not start {name} and kept {state.get("active")}')
            if self.now() >= deadline:
                raise Failed(f'The supervisor did not promote {name} within {self.promote_timeout // MINUTE} minutes; '
                             + SUPERVISOR_HELP)

    def restart_dashboard(self, release):
        """Restart the dashboard on ``release``'s files through the supervisor's own control file: select the same
        files under a second name, <release>.restart (or <release> again from <release>.restart), and the supervisor
        stops its child and starts that one after its health checks, keeping the old one if it fails. Nothing is
        stopped from here: the dashboard runs in the supervisor's S4U logon session, which this account cannot
        touch, and no administrator rights are needed. Returns the name now active."""
        alias = release[:-len(RESTART_SUFFIX)] if release.endswith(RESTART_SUFFIX) else release + RESTART_SUFFIX
        files = tree_files(self.releases / release)
        if (self.releases / alias).exists():
            if tree_files(self.releases / alias) != files:
                raise Failed(f'releases\\{alias} exists with files other than {release}\'s, so the dashboard was not '
                             f'restarted on the restored code; ' + SUPERVISOR_HELP)
        else:
            self.copy_release(self.releases / release, alias)
        self.say(f'Restarting the dashboard on the restored code: selecting {alias}, a copy of {release}')
        self.select(alias)
        return alias

    def request_watcher_restart(self):
        marked = self.now()
        (self.project / RESTART_MARKER).write_text(f'release pipeline {datetime.now().isoformat()}\n',
                                                   encoding='utf-8')
        self.say('Asked the watcher to restart between jobs (inbox\\.resume-bot-restart)')
        return marked

    def wait_for_watcher(self, code, since):
        """Until a watcher process started after ``since`` runs ``code``."""
        deadline = self.now() + self.watcher_timeout
        note = self.now() + 5 * MINUTE
        while True:
            self.sleep(self.poll)
            try:
                health = self.watcher_health()
            except (OSError, ValueError):  # being rewritten
                health = {}
            if (health.get('code') == code and float(health.get('started') or 0) > since
                    and float(health.get('last_scan') or 0) > since and not health.get('restarting')):
                self.say(f'The watcher restarted on that code (process {health.get("pid")})')
                return
            if self.now() >= deadline:
                raise Failed(f'The watcher did not restart within {self.watcher_timeout // MINUTE} minutes')
            if self.now() >= note:
                self.say('The watcher is still finishing a job; waiting')
                note += 5 * MINUTE

    def fresh_health(self):
        try:
            health = self.watcher_health()
        except (OSError, ValueError):
            raise Failed('The watcher heartbeat (inbox\\.resume-bot-health.json) is unreadable') from None
        age = self.now() - float(health.get('last_scan') or 0)
        if age > 5 * MINUTE:
            raise Failed(f'The watcher is offline: its last scan was {age / MINUTE:.0f} minutes ago')
        return health

    def ancestor(self, older, newer):
        result = self.command(['git', '-C', str(self.project), 'merge-base', '--is-ancestor', older, newer])
        if result.returncode not in (0, 1):
            raise Failed(f'git merge-base failed: {tail(result)}')
        return result.returncode == 0

    def report(self, error):
        if isinstance(error, Failed):
            self.say(f'FAILED: {error}')
        else:
            self.say('ERROR: ' + ''.join(traceback.format_exception(error)).rstrip())

    def say(self, message):
        with open(self.log_path, 'a', encoding='utf-8') as stream:
            stream.write(f'{datetime.now().isoformat(timespec="seconds")} {message}\n')

    # ---- the host: every outside effect goes through these, so tests can replace them --------------------------------

    def now(self):
        return time.time()

    def sleep(self, seconds):
        time.sleep(seconds)

    def command(self, args, *, cwd=None, env=None, timeout=10 * MINUTE, binary=False):
        try:
            # pythonw (the task) has no console handles: give every child an empty stdin and captured output.
            return subprocess.run([str(arg) for arg in args], cwd=cwd, env=env, capture_output=True, timeout=timeout,
                                  stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, **({} if binary else
                                                              {'text': True, 'encoding': 'utf-8', 'errors': 'replace'}))
        except subprocess.TimeoutExpired:
            raise Failed(f'{Path(str(args[0])).name} {args[1] if len(args) > 1 else ""} timed out after '
                         f'{timeout // MINUTE} minutes') from None

    def git(self, *args, check=True, strip=True, binary=False):
        result = self.command(['git', '-C', str(self.project), *args], binary=binary)
        if check and result.returncode:
            raise Failed(f'git {args[0]} failed: {tail(result)}')
        if binary:
            return result.stdout
        return result.stdout.strip() if strip else result.stdout

    def supervisor(self, *args, env=None, timeout=MINUTE):
        return self.command([self.dashboard_python, self.home / 'dashboard_supervisor.py', *args], cwd=self.home,
                            env=env, timeout=timeout)

    def release_state(self):
        return read_json(self.home / 'release-state.json')

    def watcher_health(self):
        return read_json(self.project / HEALTH)

    def requirements_check(self, python, requirements):
        return self.command([python, '-I', '-c', REQUIREMENTS_CHECK, requirements], timeout=2 * MINUTE)

    def github(self, path):
        """GET a path under the repository's REST API: through the signed-in gh CLI when it works, else anonymously
        (the repository is public)."""
        gh = shutil.which('gh') or r'C:\Program Files\GitHub CLI\gh.exe'
        if Path(gh).is_file():
            result = self.command([gh, 'api', f'repos/{REPOSITORY}/{path}'], timeout=MINUTE,
                                  env=dict(os.environ, GH_PROMPT_DISABLED='1', NO_COLOR='1'))
            if not result.returncode:
                return json.loads(result.stdout)
        request = Request(f'https://api.github.com/repos/{REPOSITORY}/{path}',
                          headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'resumeops-release'})
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    def start_backup(self):
        return self.command(['schtasks.exe', '/Run', '/TN', BACKUP_TASK], timeout=MINUTE)

    def backup_status(self):
        return read_json(self.backup_home / 'status.json')

    def restic(self, command, snapshot):
        return self.command(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                             '-File', self.deploy / 'Invoke-Restic.ps1', '-Command', command, '-Snapshot', snapshot,
                             '-BackupHome', self.backup_home], timeout=10 * MINUTE)

    def public_gate(self, url):
        """Status and Location of the public homepage requested without credentials (redirects not followed)."""
        parts = urlsplit(url)
        connection = http.client.HTTPSConnection(parts.hostname, parts.port or 443, timeout=20)
        try:
            connection.request('GET', '/', headers={'User-Agent': 'resumeops-release'})
            response = connection.getresponse()
            return response.status, response.getheader('Location', '')
        finally:
            connection.close()

    def acceptance_job(self, source, output):
        """One live AI-to-PDF job: the deployed resume_bot, the production model and the shared GPU gate, but its
        own output folder and no MongoDB, so nothing reaches candidate records."""
        env = {key: value for key, value in os.environ.items() if not key.startswith('RESUMEOPS_MONGODB')}
        env.update(PYTHONUTF8='1', RESUMEOPS_GPU_GATE=str(self.project / '.resumeops-gpu'))
        env['PATH'] = os.pathsep.join([*self.config.get('tool_paths', []), env.get('PATH', '')])
        return self.command([self.project_python, '-m', 'resume_bot', 'run', '--input', source, '--output', output,
                             '--model', self.config['model']], cwd=self.project, env=env,
                            timeout=self.acceptance_timeout)


# Runs in each Python environment: are the commit's requirements already installed? (pip is never run here.)
REQUIREMENTS_CHECK = r'''
import sys, importlib.metadata as metadata
from pip._vendor.packaging.requirements import Requirement
problems = []
for line in sys.argv[1].splitlines():
    line = line.split('#')[0].strip()
    if not line or line.startswith('-'):
        continue
    requirement = Requirement(line)
    if requirement.marker and not requirement.marker.evaluate():
        continue
    try:
        version = metadata.version(requirement.name)
    except metadata.PackageNotFoundError:
        problems.append(requirement.name + ' is not installed')
        continue
    if not requirement.specifier.contains(version, prereleases=True):
        problems.append(f'{requirement.name} {version} does not satisfy {requirement.specifier}')
print('; '.join(problems))
sys.exit(1 if problems else 0)
'''


@contextmanager
def exclusive(path):
    """Yields True while this process holds the deploy lock, False if another run holds it."""
    stream = open(path, 'a+b')
    try:
        try:
            if os.name == 'nt':
                import msvcrt
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True
    finally:
        stream.close()


def process_stage(deploy, path, pipeline=Pipeline):
    """Run the pipeline for one staged release, then move its record to history\\. Returns the RESULT text."""
    deploy = Path(deploy)
    for folder in ('logs', 'history'):
        (deploy / folder).mkdir(exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    try:
        stage = read_json(path)
        sha, pr = str(stage['sha']), int(stage['pr'])
        if not SHA.fullmatch(sha) or pr < 1:
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        stage, sha = {'file': Path(path).name}, None
    log = deploy / 'logs' / f'{sha[:7] if sha else "invalid"}-{stamp}.log'

    def finish(result, details, started=None):
        """Append the RESULT line and write history\\<log>.json (see HISTORY_FIELDS)."""
        finished = datetime.now()
        with open(log, 'a', encoding='utf-8') as stream:
            stream.write(f'{finished.isoformat(timespec="seconds")} RESULT: {result}\n')
        record = {field: None for field in HISTORY_FIELDS}
        record.update(stage, **details, result=result, log=log.name,
                      finished_at=finished.isoformat(timespec='seconds'),
                      duration_seconds=round((finished - started).total_seconds()) if started else None)
        write_json(deploy / 'history' / f'{log.stem}.json', record)
        Path(path).unlink(missing_ok=True)
        return result

    if sha is None:
        return finish(f'rejected: {Path(path).name} is not a valid stage record (run stage.py)',
                      {'status': 'rejected'})
    if stage.get('started_at'):
        with open(log, 'a', encoding='utf-8') as stream:
            stream.write(f'{datetime.now().isoformat(timespec="seconds")} The run that started at '
                         f'{stage["started_at"]} ({stage.get("log")}) never finished: the laptop restarted or the run '
                         'was stopped. It is not resumed automatically. Check release-state.json, the project root '
                         'and the watcher, then stage the release again.\n')
        # started_at stays the interrupted run's; its log is named in interrupted_log. No duration: it never ended.
        return finish('interrupted: operator must check production, then stage again',
                      {'status': 'interrupted', 'interrupted_log': stage.get('log')})
    started = datetime.now()
    stage = {**stage, 'started_at': started.isoformat(timespec='seconds'), 'log': log.name}
    write_json(path, stage)  # an interrupted run is recognised by this on the next run
    try:
        runner = pipeline(deploy, log)
        result = runner.run(sha, pr)
        details = runner.record()
    except Exception as error:  # noqa: BLE001 - e.g. an unreadable dashboard-config.json, before anything changed
        with open(log, 'a', encoding='utf-8') as stream:
            stream.write('ERROR: ' + traceback.format_exc())
        result = 'failed before cutover; production unchanged'
        details = {'status': 'failed_before_cutover', 'failure': describe(error)}
    return finish(result, details, started)


def main(deploy=HERE):
    deploy = Path(deploy)
    staged = sorted((deploy / 'pending').glob('*.json')) if (deploy / 'pending').is_dir() else []
    if not staged:
        return 0
    with exclusive(deploy / '.deploy.lock') as held:
        if not held:
            return 0  # another run is deploying
        result = process_stage(deploy, staged[0])
    return 0 if result in ('deployed', 'already deployed') else 1


if __name__ == '__main__':
    sys.exit(main())
