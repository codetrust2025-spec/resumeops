"""The release pipeline (deploy/): AGENTS.md step 4 stages a merged commit, and the "ResumeOps Auto Deploy" task deploys
it or changes nothing.

Lost in the Dec 2026 Windows reset because it lived only on the laptop. These tests run it against real git
repositories in a temporary folder, with the host (CI, backup, supervisor, watcher, public site, model) replaced."""
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy'))
import auto_deploy  # noqa: E402
import stage as stager  # noqa: E402

SUPERVISOR = (ROOT / 'dashboard_supervisor.py').read_text(encoding='utf-8')
FICTIONAL = json.dumps({'full_name': 'Test Example', 'email': 'test@example.com'})


def git(cwd, *args):
    return subprocess.run(['git', '-c', 'core.autocrlf=false', *args], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout.strip()


def remove(folder):
    def writable(function, path, _):  # git object files are read-only on Windows
        os.chmod(path, stat.S_IWRITE)
        function(path)
    shutil.rmtree(folder, **{'onexc' if sys.version_info >= (3, 12) else 'onerror': writable})


def commit(repo, files, message):
    for name, text in files.items():
        path = Path(repo) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8', newline='\n')
    git(repo, 'add', '-A')
    git(repo, 'commit', '--quiet', '-m', message)
    return git(repo, 'rev-parse', 'HEAD')


class Host(auto_deploy.Pipeline):
    """The pipeline with every outside effect replaced by a small model of the laptop."""
    checks = {name: 'success' for name in auto_deploy.REQUIRED_CHECKS}
    merged_as = None  # the pull request's merge commit; the staged sha unless a test says otherwise
    verify_fails = False
    promote_fails = False
    acceptance_fails = False
    snapshot_files = None  # files the snapshot listing holds; what the backup reported unless a test says otherwise
    public = (302, 'https://team.cloudflareaccess.com/cdn-cgi/access/login/resumeops.example')

    def __init__(self, deploy, log):
        super().__init__(deploy, log)
        self.backup_home = self.deploy.parent.parent / 'ResumeOpsBackup'
        self.clock = 1_000_000.0
        self.events = []
        self.watcher_code = auto_deploy.code_fingerprint(self.project / 'resume_bot')
        self.watcher_pid, self.watcher_started = 1, 900_000.0

    def now(self):
        return self.clock

    def sleep(self, seconds):
        self.clock += seconds

    def github(self, path):
        if path.startswith('pulls/'):
            self.events.append('pull request')
            return {'merged': True, 'merge_commit_sha': self.merged_as or self.sha}
        self.events.append('ci')
        return {'check_runs': [{'id': 1, 'name': name, 'head_sha': self.sha, 'status': 'completed',
                                'conclusion': conclusion} for name, conclusion in self.checks.items()]}

    def run(self, sha, pr):
        self.sha = sha
        return super().run(sha, pr)

    def requirements_check(self, python, requirements):
        return subprocess.CompletedProcess([], 0, '', '')

    def start_backup(self):
        self.events.append('backup')
        (self.backup_home / 'logs').mkdir(parents=True, exist_ok=True)
        (self.backup_home / 'status.json').write_text(json.dumps(
            {'last_success': self.clock + 1, 'snapshot': 'abcdef12', 'last_error': None}), encoding='utf-8')
        (self.backup_home / 'logs' / 'backup.log').write_text(
            '2026-12-07T16:35:01 backup ok snapshot=abcdef12 sqlite=2 files_new=0 files_changed=3 total_files=5 '
            'bytes=100\n', encoding='utf-8')
        return subprocess.CompletedProcess([], 0, '', '')

    def restic(self, command, snapshot):
        self.events.append(f'restic {command}')
        if command == 'snapshots':
            return subprocess.CompletedProcess([], 0, json.dumps([{'paths': [str(self.project)]}]), '')
        count = 5 if self.snapshot_files is None else self.snapshot_files
        names = ['a.sqlite3.bak', 'b.sqlite3.bak'] + [f'file{n}' for n in range(count - 2)]
        lines = [json.dumps({'struct_type': 'snapshot'})] + [
            json.dumps({'struct_type': 'node', 'type': 'file', 'name': name}) for name in names]
        return subprocess.CompletedProcess([], 0, '\n'.join(lines), '')

    def supervisor(self, *args, env=None, timeout=None):
        self.events.append(' '.join(args[:2]))
        state = self.release_state()
        if args[0] == 'verify':
            self.verified_code_root = env['RESUMEOPS_CODE_ROOT']
            return subprocess.CompletedProcess([], int(self.verify_fails), 'verify output', '')
        if args[0] == 'select':
            assert args[1] != state['active']  # dashboard_supervisor.py select refuses the active release
            # The supervisor stops the dashboard and starts the selected release (or, if it fails, the active one
            # again) on the resume_bot on disk.
            self.started_on = auto_deploy.code_fingerprint(self.project / 'resume_bot')
            if self.promote_fails and args[1] == 'live-' + self.sha[:7]:  # it keeps the previous release
                return subprocess.CompletedProcess([], 0, '', '')
            auto_deploy.write_json(self.home / 'release-state.json', {'active': args[1], 'previous': state['active']})
        return subprocess.CompletedProcess([], 0, '', '')

    def watcher_health(self):
        marker = self.project / auto_deploy.RESTART_MARKER
        if marker.exists():  # the watcher finishes its job, exits, and its launcher starts it on the code on disk
            marker.unlink()
            self.watcher_code = auto_deploy.code_fingerprint(self.project / 'resume_bot')
            self.watcher_pid, self.watcher_started = self.watcher_pid + 1, self.clock
            self.events.append('watcher restarted')
        return {'code': self.watcher_code, 'last_scan': self.clock, 'pid': self.watcher_pid,
                'started': self.watcher_started}

    def public_gate(self, url):
        self.events.append('public gate')
        return self.public

    def acceptance_job(self, source, output):
        self.events.append('acceptance')
        if self.acceptance_fails:
            return subprocess.CompletedProcess([], 1, 'Traceback: model unavailable', '')
        folder = Path(output) / 'test-example'
        folder.mkdir(parents=True)
        (folder / 'resume.pdf').write_bytes(b'%PDF-1.5')
        report = {'status': 'built', 'model': self.config['model'], 'output': str(folder),
                  'source_sha256': hashlib.sha256(Path(source).read_bytes()).hexdigest(),
                  'pdf_checks': {'pages': 1, 'required_facts_present': True}}
        return subprocess.CompletedProcess([], 0, 'progress line\n' + json.dumps(report, indent=2), '')


class Laptop:
    """GitHub (an upstream repository) and the laptop: the project root cloned from it, at the commit that runs, and
    the dashboard folder with the active release."""

    def __init__(self, test, detached=True, new=None, **changes):
        self.folder = Path(tempfile.mkdtemp())
        test.addCleanup(remove, self.folder)
        upstream = self.folder / 'upstream'
        upstream.mkdir()
        git(upstream, 'init', '--quiet', '-b', 'main')
        git(upstream, 'config', 'user.email', 'test@example.com')
        git(upstream, 'config', 'user.name', 'Test')
        base = {'dashboard/index.html': '<p>old</p>\n', 'dashboard_supervisor.py': SUPERVISOR,
                'requirements.txt': 'PyJWT\n', 'resume_bot/pipeline.py': 'OLD = 1\n',
                'examples/sample_candidate.json': FICTIONAL, 'tests/fixtures/java_backend_fictional.json': FICTIONAL,
                '.gitignore': 'inbox/\n'}
        self.old = commit(upstream, base, 'old')
        self.project = self.folder / 'project'
        git(self.folder, 'clone', '--quiet', str(upstream), str(self.project))
        if detached:  # the laptop runs detached at the deployed commit (since the Dec 2026 recovery)
            git(self.project, 'checkout', '--quiet', '--detach', self.old)
        (self.project / 'inbox').mkdir()
        (self.project / 'inbox' / 'candidate.json').write_text('{"private": true}', encoding='utf-8')
        # The new commit changes the dashboard and resume_bot, unless a test gives its files (``new``).
        self.new = commit(upstream, new or {'dashboard/index.html': '<p>new</p>\n', 'resume_bot/pipeline.py': 'NEW = 1\n',
                                            **changes}, 'new')
        self.home = self.folder / 'ResumeOpsDashboard'
        self.deploy = self.home / 'deploy'
        self.deploy.mkdir(parents=True)
        (self.home / 'dashboard_supervisor.py').write_text(SUPERVISOR, encoding='utf-8')
        (self.home / 'dashboard-config.json').write_text(json.dumps(
            {'project_root': str(self.project), 'model': 'qwen2.5:7b', 'web_url': 'https://resumeops.example'}),
            encoding='utf-8')
        self.active = 'live-' + self.old[:7]
        self.release_from(self.old, self.active)
        self.state = {'active': self.active, 'previous': None}
        (self.home / 'release-state.json').write_text(json.dumps(self.state), encoding='utf-8')

    def release_from(self, sha, name):
        """releases\\<name> as the pipeline builds it: git archive (with this git's line-ending settings), plus the
        Python cache a running dashboard writes."""
        archive = subprocess.run(['git', '-C', str(self.project), 'archive', '--format=tar', sha, 'dashboard'],
                                 check=True, capture_output=True).stdout
        export = self.folder / 'export' / name
        with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
            bundle.extractall(export, filter='data')
        folder = self.home / 'releases' / name
        shutil.copytree(export / 'dashboard', folder)
        (folder / '__pycache__').mkdir()
        (folder / '__pycache__' / 'resume_dashboard.cpython-312.pyc').write_bytes(b'cache')
        return folder

    def deploy_new(self, host=Host, pr=7):
        staged = stager.stage(self.new, pr, self.deploy)
        hosts = []

        def build(deploy, log):
            hosts.append(host(deploy, log))
            return hosts[-1]

        result = auto_deploy.process_stage(self.deploy, staged, pipeline=build)
        self.host = hosts[0] if hosts else None
        self.log = next((self.deploy / 'logs').glob('*.log')).read_text(encoding='utf-8')
        return result

    def head(self):
        return git(self.project, 'rev-parse', 'HEAD')

    def release_state(self):
        return json.loads((self.home / 'release-state.json').read_text(encoding='utf-8'))


class DeployTests(unittest.TestCase):
    def assert_unchanged(self, laptop):
        self.assertEqual(laptop.head(), laptop.old)
        self.assertEqual(laptop.release_state(), laptop.state)
        self.assertFalse((laptop.home / 'releases' / ('live-' + laptop.new[:7])).exists())
        self.assertNotIn('select', ' '.join(laptop.host.events))
        self.assertEqual((laptop.project / 'inbox' / 'candidate.json').read_text(encoding='utf-8'), '{"private": true}')
        self.assertIn('RESULT: failed before cutover; production unchanged', laptop.log)

    def test_a_merged_commit_is_checked_backed_up_verified_cut_over_and_accepted(self):
        laptop = Laptop(self)
        result = laptop.deploy_new()
        self.assertEqual(result, 'deployed', laptop.log)
        name = 'live-' + laptop.new[:7]
        self.assertTrue(laptop.log.rstrip().endswith('RESULT: deployed'))
        self.assertEqual(laptop.head(), laptop.new)
        self.assertEqual(laptop.release_state(), {'active': name, 'previous': laptop.active})
        self.assertEqual((laptop.home / 'releases' / name / 'index.html').read_text(encoding='utf-8').strip(),
                         '<p>new</p>')
        events = laptop.host.events
        # CI on that exact commit, then a verified backup, then the release verified on the alternate port, all
        # before anything changes; the smoke checks and both acceptance jobs after the cutover.
        order = ['pull request', 'config', 'ci', 'backup', 'restic snapshots', 'restic ls', 'verify ' + name, 'select ' + name,
                 'watcher restarted', 'check', 'public gate', 'acceptance', 'acceptance']
        positions = [events.index(event) for event in order[:-1]] + [len(events) - 1 - events[::-1].index('acceptance')]
        self.assertEqual(positions, sorted(positions), events)
        # The release was verified against the commit's own resume_bot, not the project root's older code.
        verified = Path(laptop.host.verified_code_root) / 'resume_bot' / 'pipeline.py'
        self.assertEqual(verified.read_text(encoding='utf-8').strip(), 'NEW = 1')
        # The dashboard and the watcher run the same, deployed code.
        self.assertEqual(laptop.host.watcher_code, auto_deploy.code_fingerprint(laptop.project / 'resume_bot'))
        self.assertEqual(laptop.host.started_on, laptop.host.watcher_code)
        for item in ('local_dashboard: PASS', 'release_state: PASS', 'watcher_code: PASS', 'public_access_gate: PASS',
                     'authenticated_https_session: BLOCKED', 'Acceptance 1/2: PASS', 'Acceptance 2/2: PASS'):
            self.assertIn(item, laptop.log)
        self.assertEqual(list((laptop.deploy / 'pending').glob('*.json')), [])
        record = json.loads(next((laptop.deploy / 'history').glob('*.json')).read_text(encoding='utf-8'))
        self.assertEqual((record['sha'], record['pr'], record['result']), (laptop.new, 7, 'deployed'))
        self.assertEqual((laptop.project / 'inbox' / 'candidate.json').read_text(encoding='utf-8'), '{"private": true}')

    def test_a_failed_check_changes_nothing(self):
        class FailedCheck(Host):
            checks = {**Host.checks, 'checks (live)': 'failure'}

        laptop = Laptop(self)
        laptop.deploy_new(FailedCheck)
        self.assertIn('CI failed on this commit: checks (live) (failure)', laptop.log)
        self.assertNotIn('backup', laptop.host.events)
        self.assert_unchanged(laptop)

    def test_it_waits_for_every_check_on_the_exact_commit(self):
        class SlowCI(Host):
            def github(self, path):
                runs = super().github(path)
                if path.startswith('commits/') and self.events.count('ci') < 3:
                    runs['check_runs'] = [dict(run, status='in_progress', conclusion=None) if run['name'] == 'image'
                                          else run for run in runs['check_runs'][1:]]
                return runs

        laptop = Laptop(self)
        self.assertEqual(laptop.deploy_new(SlowCI), 'deployed', laptop.log)
        self.assertEqual(laptop.host.events.count('ci'), 3)
        self.assertIn('Waiting for CI: image', laptop.log)

    def test_a_commit_that_is_not_the_pull_requests_merge_is_refused(self):
        class OtherMerge(Host):
            merged_as = 'f' * 40

        laptop = Laptop(self)
        laptop.deploy_new(OtherMerge)
        self.assertIn('Pull request #7 was not merged as', laptop.log)
        self.assertNotIn('ci', laptop.host.events)
        self.assert_unchanged(laptop)

    def test_uncommitted_changes_in_the_project_root_stop_the_release_and_are_kept(self):
        laptop = Laptop(self)
        (laptop.project / 'requirements.txt').write_text('edited on the laptop\n', encoding='utf-8')
        laptop.deploy_new()
        self.assertIn('uncommitted changes to tracked files', laptop.log)
        self.assertEqual((laptop.project / 'requirements.txt').read_text(encoding='utf-8'), 'edited on the laptop\n')
        self.assert_unchanged(laptop)

    def test_a_supervisor_change_needs_the_administrator_install_first(self):
        laptop = Laptop(self, **{'dashboard_supervisor.py': SUPERVISOR + '# changed\n'})
        laptop.deploy_new()
        self.assertIn('Install-ResumeOpsBoot.ps1', laptop.log)
        self.assert_unchanged(laptop)

    def test_an_offline_watcher_stops_the_release(self):
        class Offline(Host):
            def watcher_health(self):
                return dict(super().watcher_health(), last_scan=self.clock - 3600)

        laptop = Laptop(self)
        laptop.deploy_new(Offline)
        self.assertIn('The watcher is offline', laptop.log)
        self.assert_unchanged(laptop)

    def test_a_backup_that_does_not_read_back_complete_stops_the_release(self):
        class ShortSnapshot(Host):
            snapshot_files = 4

        laptop = Laptop(self)
        laptop.deploy_new(ShortSnapshot)
        self.assertIn('holds 4 files and 2 database copies; the backup reported 5 and 2', laptop.log)
        self.assertNotIn('verify', ' '.join(laptop.host.events))
        self.assert_unchanged(laptop)

    def test_an_incomplete_production_configuration_stops_the_release_before_anything_changes(self):
        # After the 3 Dec 2026 reset, dashboard-config.json had no operator_accounts and no automation_first, and
        # every deploy passed while resumeops.tech opened the classic builder.
        class Unconfigured(Host):
            def supervisor(self, *args, env=None, timeout=None):
                if args[0] == 'config':
                    self.events.append('config')
                    return subprocess.CompletedProcess(
                        [], 1, '', 'RuntimeError: dashboard-config.json: "operator_accounts" is missing')
                return super().supervisor(*args, env=env, timeout=timeout)

        laptop = Laptop(self)
        laptop.deploy_new(Unconfigured)
        self.assertIn('The production configuration is incomplete or not in use: RuntimeError: dashboard-config.json: '
                      '"operator_accounts" is missing', laptop.log)
        self.assertNotIn('backup', laptop.host.events)
        self.assert_unchanged(laptop)

    def test_a_release_that_fails_its_preflight_is_never_selected(self):
        class Broken(Host):
            verify_fails = True

        laptop = Laptop(self)
        laptop.deploy_new(Broken)
        self.assertIn('failed its preflight on port 18765', laptop.log)
        self.assertEqual(laptop.head(), laptop.old)
        self.assertEqual(laptop.release_state(), laptop.state)
        self.assertNotIn('select', ' '.join(laptop.host.events))

    def test_an_existing_release_folder_with_other_files_is_never_replaced(self):
        laptop = Laptop(self)
        folder = laptop.home / 'releases' / ('live-' + laptop.new[:7])
        folder.mkdir(parents=True)
        (folder / 'index.html').write_text('<p>something else</p>\n', encoding='utf-8')
        laptop.deploy_new()
        self.assertIn('already exists with different files', laptop.log)
        self.assertEqual((folder / 'index.html').read_text(encoding='utf-8'), '<p>something else</p>\n')
        self.assertEqual(laptop.head(), laptop.old)

    def test_a_failure_after_the_cutover_rolls_back_code_release_and_watcher(self):
        class FailedAcceptance(Host):
            acceptance_fails = True

        laptop = Laptop(self)
        result = laptop.deploy_new(FailedAcceptance)
        self.assertEqual(result, f'rolled back to {laptop.active}', laptop.log)
        self.assertIn('Acceptance job 1 (examples/sample_candidate.json) failed', laptop.log)
        self.assertEqual(laptop.head(), laptop.old)
        self.assertEqual(laptop.release_state()['active'], laptop.active)
        old_code = auto_deploy.code_fingerprint(laptop.project / 'resume_bot')
        self.assertEqual((laptop.project / 'resume_bot' / 'pipeline.py').read_text(encoding='utf-8'), 'OLD = 1\n')
        self.assertEqual(laptop.host.watcher_code, old_code)
        self.assertEqual(laptop.host.started_on, old_code)  # the previous release started on the previous code
        self.assertEqual((laptop.project / 'inbox' / 'candidate.json').read_text(encoding='utf-8'), '{"private": true}')
        self.assertTrue(laptop.log.rstrip().endswith(f'RESULT: rolled back to {laptop.active}'))

    def test_no_branch_moves_and_a_rollback_returns_to_the_branch(self):
        class FailedAcceptance(Host):
            acceptance_fails = True

        laptop = Laptop(self, detached=False)
        self.assertEqual(laptop.deploy_new(), 'deployed', laptop.log)
        self.assertEqual(git(laptop.project, 'rev-parse', 'main'), laptop.old)  # the deploy moved no branch
        self.assertEqual(git(laptop.project, 'rev-parse', 'HEAD'), laptop.new)

        laptop = Laptop(self, detached=False)
        laptop.deploy_new(FailedAcceptance)
        self.assertEqual(git(laptop.project, 'symbolic-ref', '--short', 'HEAD'), 'main')
        self.assertEqual(laptop.head(), laptop.old)

    def test_a_release_the_supervisor_refuses_is_rolled_back_and_the_old_dashboard_restarted(self):
        class Refused(Host):
            promote_fails = True

        laptop = Laptop(self)
        result = laptop.deploy_new(Refused)
        alias = laptop.active + '.restart'
        self.assertEqual(result, f'rolled back to {laptop.active} (its files run as {alias})', laptop.log)
        self.assertIn('could not start', laptop.log)
        self.assertEqual(laptop.head(), laptop.old)
        old_code = auto_deploy.code_fingerprint(laptop.project / 'resume_bot')
        # The supervisor restarted the previous release while the new code was on disk. It is restarted again on the
        # restored code through the supervisor's control file (a normal account cannot stop the dashboard process):
        # the previous release's files, selected under a second name. No process was stopped from the pipeline.
        events = laptop.host.events
        self.assertEqual([event for event in events if event.startswith('select')],
                         ['select live-' + laptop.new[:7], 'select ' + alias])
        self.assertEqual(laptop.release_state(), {'active': alias, 'previous': laptop.active})
        self.assertEqual(laptop.host.started_on, old_code)
        self.assertEqual(auto_deploy.tree_files(laptop.home / 'releases' / alias),
                         auto_deploy.tree_files(laptop.home / 'releases' / laptop.active))
        self.assertFalse((laptop.home / 'releases' / alias / '__pycache__').exists())
        self.assertEqual(laptop.host.watcher_code, old_code)
        record = history(laptop.deploy)
        self.assertEqual(record['rollback'], {'to_release': laptop.active, 'to_commit': laptop.old,
                                              'restarted_as': alias, 'error': None})
        self.assertTrue(record['dashboard_restarted'])

    def test_a_dashboard_restart_toggles_between_two_names_for_the_same_files(self):
        laptop = Laptop(self)
        host = Host(laptop.deploy, laptop.deploy / 'test.log')
        host.sha = laptop.new
        alias = laptop.active + '.restart'
        self.assertEqual(host.restart_dashboard(laptop.active), alias)
        self.assertEqual(laptop.release_state(), {'active': alias, 'previous': laptop.active})
        self.assertEqual(host.restart_dashboard(alias), laptop.active)  # back to the original name, no new folder
        self.assertEqual(laptop.release_state(), {'active': laptop.active, 'previous': alias})
        self.assertEqual(host.restart_dashboard(laptop.active), alias)  # the existing copy is reused
        self.assertEqual(sorted(path.name for path in (laptop.home / 'releases').iterdir()), sorted([laptop.active, alias]))
        # A folder of that name with other files is never selected or replaced.
        (laptop.home / 'releases' / laptop.active / 'index.html').write_text('<p>edited</p>\n', encoding='utf-8')
        with self.assertRaises(auto_deploy.Failed) as refused:
            host.restart_dashboard(alias)
        self.assertIn('Install-ResumeOpsBoot.ps1 -Start', str(refused.exception))
        self.assertEqual(laptop.release_state()['active'], alias)

    def test_a_commit_that_changes_nothing_that_runs_restarts_nothing(self):
        laptop = Laptop(self, new={'docs/notes.md': 'Only documentation changes.\n', 'deploy/tool.py': 'X = 1\n'})
        self.assertEqual(laptop.deploy_new(), 'deployed', laptop.log)
        self.assertEqual(laptop.head(), laptop.new)
        self.assertEqual(laptop.release_state(), laptop.state)  # still the same release: never selected
        self.assertFalse((laptop.home / 'releases' / ('live-' + laptop.new[:7])).exists())
        events = laptop.host.events
        self.assertNotIn('select', ' '.join(events))
        self.assertNotIn('watcher restarted', events)
        self.assertEqual(laptop.host.watcher_pid, 1)
        # It is still verified against the commit, then smoke-checked and accepted like any release.
        self.assertIn('verify ' + laptop.active, events)
        self.assertEqual(events.count('acceptance'), 2)
        self.assertIn('keeps running and nothing restarts', laptop.log)
        record = history(laptop.deploy)
        self.assertEqual((record['status'], record['release'], record['previous_release'], record['dashboard_restarted'],
                          record['watcher_restarted']), ('deployed', laptop.active, laptop.active, False, False))

    def test_a_rollback_of_a_commit_that_changed_nothing_that_runs_restarts_nothing(self):
        class FailedAcceptance(Host):
            acceptance_fails = True

        laptop = Laptop(self, new={'docs/notes.md': 'Only documentation changes.\n'})
        self.assertEqual(laptop.deploy_new(FailedAcceptance), f'rolled back to {laptop.active}', laptop.log)
        self.assertEqual(laptop.head(), laptop.old)
        self.assertEqual(laptop.release_state(), laptop.state)
        self.assertNotIn('select', ' '.join(laptop.host.events))
        self.assertNotIn('watcher restarted', laptop.host.events)
        record = history(laptop.deploy)
        self.assertEqual((record['dashboard_restarted'], record['watcher_restarted']), (False, False))
        self.assertEqual(record['rollback']['restarted_as'], None)

    def test_a_watcher_caught_restarting_during_a_rollback_is_restarted_on_the_restored_code(self):
        # Its next process may have loaded the code before the rollback restored it: it is restarted once more.
        class Restarting(Host):
            acceptance_fails = True

            def watcher_health(self):
                health = super().watcher_health()
                if 'acceptance' in self.events and self.watcher_pid == 1:
                    health['restarting'] = True
                return health

        laptop = Laptop(self, new={'docs/notes.md': 'Only documentation changes.\n'})
        self.assertEqual(laptop.deploy_new(Restarting), f'rolled back to {laptop.active}', laptop.log)
        self.assertIn('watcher restarted', laptop.host.events)
        self.assertEqual(history(laptop.deploy)['watcher_restarted'], True)

    def test_a_change_to_any_resume_bot_file_restarts_the_dashboard_and_the_watcher(self):
        # roles.json is data the watcher reads, not a module: the code fingerprint does not change, but the watcher
        # and the dashboard (which imports resume_bot from the project root) must still restart on it.
        laptop = Laptop(self, new={'resume_bot/roles.json': '{"roles": ["Data Engineer"]}\n'})
        self.assertEqual(laptop.deploy_new(), 'deployed', laptop.log)
        name = 'live-' + laptop.new[:7]
        self.assertEqual(laptop.release_state(), {'active': name, 'previous': laptop.active})
        self.assertIn('watcher restarted', laptop.host.events)
        self.assertEqual(laptop.host.watcher_pid, 2)
        record = history(laptop.deploy)
        self.assertEqual((record['dashboard_restarted'], record['watcher_restarted']), (True, True))

    def test_an_open_public_site_fails_the_smoke_checks(self):
        class Open(Host):
            public = (200, '')

        laptop = Laptop(self)
        self.assertEqual(laptop.deploy_new(Open), f'rolled back to {laptop.active}', laptop.log)
        self.assertIn('answered 200 without Cloudflare Access', laptop.log)
        self.assertEqual(laptop.head(), laptop.old)

    def test_an_interrupted_run_is_reported_not_resumed(self):
        laptop = Laptop(self)
        staged = stager.stage(laptop.new, 7, laptop.deploy)
        record = json.loads(staged.read_text(encoding='utf-8'))
        staged.write_text(json.dumps({**record, 'started_at': '2026-12-07T10:00:00'}), encoding='utf-8')
        ran = []
        result = auto_deploy.process_stage(laptop.deploy, staged, pipeline=lambda *a: ran.append(a))
        self.assertTrue(result.startswith('interrupted'))
        self.assertEqual(ran, [])
        self.assertFalse(staged.exists())
        self.assertEqual(laptop.head(), laptop.old)

    def test_an_active_release_is_not_deployed_again(self):
        laptop = Laptop(self)
        git(laptop.project, 'fetch', '--quiet', 'origin')
        git(laptop.project, 'checkout', '--quiet', '--detach', laptop.new)
        name = 'live-' + laptop.new[:7]
        (laptop.home / 'release-state.json').write_text(json.dumps({'active': name, 'previous': None}),
                                                        encoding='utf-8')
        self.assertEqual(laptop.deploy_new(), 'already deployed')
        self.assertEqual(laptop.host.events, [])


def history(folder):
    """The one history record of a run, with every documented field present."""
    records = list((Path(folder) / 'history').glob('*.json'))
    assert len(records) == 1, records
    record = json.loads(records[0].read_text(encoding='utf-8'))
    missing = set(auto_deploy.HISTORY_FIELDS) - set(record)
    assert not missing, missing
    return record


class HistoryTests(unittest.TestCase):
    """deploy\\history\\ is the record of every release: when it ran, how long, how it ended, and what a rollback
    returned to. The first records (7 Dec 2026) had no start time: process_stage wrote it only to the pending file."""

    def assert_timed(self, record, at_least=0):
        started = datetime.fromisoformat(record['started_at'])
        finished = datetime.fromisoformat(record['finished_at'])
        self.assertLessEqual(started, finished)
        self.assertIsInstance(record['duration_seconds'], int)
        self.assertGreaterEqual(record['duration_seconds'], at_least)
        self.assertLessEqual(abs(record['duration_seconds'] - (finished - started).total_seconds()), 1)

    def test_a_deployment_records_its_start_duration_and_what_it_replaced(self):
        class Slow(Host):
            def acceptance_job(self, source, output):
                time.sleep(1.1)  # real time passes, so the duration is measured, not assumed
                return super().acceptance_job(source, output)

        laptop = Laptop(self)
        self.assertEqual(laptop.deploy_new(Slow), 'deployed', laptop.log)
        record = history(laptop.deploy)
        self.assert_timed(record, at_least=2)
        self.assertEqual(
            {key: record[key] for key in ('sha', 'pr', 'status', 'result', 'release', 'previous_release',
                                          'previous_commit', 'failure', 'rollback')},
            {'sha': laptop.new, 'pr': 7, 'status': 'deployed', 'result': 'deployed',
             'release': 'live-' + laptop.new[:7], 'previous_release': laptop.active, 'previous_commit': laptop.old,
             'failure': None, 'rollback': None})
        self.assertEqual((record['dashboard_restarted'], record['watcher_restarted']), (True, True))
        self.assertIn(f'Deploying {laptop.new}', (laptop.deploy / 'logs' / record['log']).read_text(encoding='utf-8'))

    def test_a_failure_before_the_cutover_records_why_and_no_rollback(self):
        class FailedCheck(Host):
            checks = {**Host.checks, 'checks (unit-a)': 'cancelled'}

        laptop = Laptop(self)
        laptop.deploy_new(FailedCheck)
        record = history(laptop.deploy)
        self.assert_timed(record)
        self.assertEqual(record['status'], 'failed_before_cutover')
        self.assertEqual(record['failure'], 'CI failed on this commit: checks (unit-a) (cancelled)')
        self.assertIsNone(record['rollback'])

    def test_a_rollback_records_what_it_returned_to_and_why(self):
        class FailedAcceptance(Host):
            acceptance_fails = True

        laptop = Laptop(self)
        laptop.deploy_new(FailedAcceptance)
        record = history(laptop.deploy)
        self.assert_timed(record)
        self.assertEqual(record['status'], 'rolled_back')
        self.assertEqual(record['result'], f'rolled back to {laptop.active}')
        self.assertTrue(record['failure'].startswith('Acceptance job 1 (examples/sample_candidate.json) failed'))
        self.assertEqual(record['rollback'], {'to_release': laptop.active, 'to_commit': laptop.old,
                                              'restarted_as': None, 'error': None})
        # Both were restarted on the new code at the cutover and again on the previous code by the rollback.
        self.assertEqual((record['dashboard_restarted'], record['watcher_restarted']), (True, True))
        self.assertEqual(laptop.host.watcher_pid, 3)

    def test_an_incomplete_rollback_records_its_error(self):
        class BrokenRollback(Host):
            acceptance_fails = True

            def supervisor(self, *args, env=None, timeout=None):
                if args[0] == 'check' and 'acceptance' in self.events:  # healthy until the rollback
                    self.events.append('check')
                    return subprocess.CompletedProcess([], 1, 'origin down', '')
                return super().supervisor(*args, env=env, timeout=timeout)

        laptop = Laptop(self)
        laptop.deploy_new(BrokenRollback)
        record = history(laptop.deploy)
        self.assertEqual(record['status'], 'rollback_incomplete')
        self.assertTrue(record['result'].startswith('FAILED and the rollback is incomplete'))
        self.assertEqual(record['rollback']['to_release'], laptop.active)
        self.assertEqual(record['rollback']['error'], 'Smoke local_dashboard failed after the rollback: origin down')

    def test_interrupted_rejected_and_repeated_runs_are_recorded(self):
        laptop = Laptop(self)
        staged = stager.stage(laptop.new, 7, laptop.deploy)
        staged.write_text(json.dumps({**json.loads(staged.read_text(encoding='utf-8')),
                                      'started_at': '2026-12-07T10:00:00', 'log': 'earlier.log'}), encoding='utf-8')
        auto_deploy.process_stage(laptop.deploy, staged, pipeline=Host)
        record = history(laptop.deploy)
        self.assertEqual((record['status'], record['started_at'], record['interrupted_log'], record['duration_seconds']),
                         ('interrupted', '2026-12-07T10:00:00', 'earlier.log', None))

        folder = Path(tempfile.mkdtemp())
        self.addCleanup(remove, folder)
        (folder / 'pending').mkdir()
        (folder / 'pending' / 'bad.json').write_text('{"sha": "4900b99", "pr": 1}', encoding='utf-8')
        auto_deploy.process_stage(folder, folder / 'pending' / 'bad.json')
        record = history(folder)
        self.assertEqual((record['status'], record['started_at'], record['duration_seconds']), ('rejected', None, None))

        laptop = Laptop(self)
        git(laptop.project, 'fetch', '--quiet', 'origin')
        git(laptop.project, 'checkout', '--quiet', '--detach', laptop.new)
        (laptop.home / 'release-state.json').write_text(json.dumps({'active': 'live-' + laptop.new[:7]}),
                                                        encoding='utf-8')
        laptop.deploy_new()
        record = history(laptop.deploy)
        self.assert_timed(record)
        self.assertEqual((record['status'], record['failure'], record['rollback']), ('already_deployed', None, None))


class AcceptanceTests(unittest.TestCase):
    def test_acceptance_jobs_use_fictional_candidates_and_never_reach_mongodb(self):
        laptop = Laptop(self)
        pipeline = auto_deploy.Pipeline(laptop.deploy, laptop.deploy / 'test.log')
        calls = []
        pipeline.command = lambda args, **options: calls.append((args, options)) or subprocess.CompletedProcess(
            args, 0, '', '')
        os.environ['RESUMEOPS_MONGODB_URI'] = 'mongodb://example.invalid'
        self.addCleanup(os.environ.pop, 'RESUMEOPS_MONGODB_URI', None)
        pipeline.acceptance_job(laptop.project / auto_deploy.ACCEPTANCE_INPUTS[0], laptop.deploy / 'out')
        args, options = calls[0]
        self.assertNotIn('RESUMEOPS_MONGODB_URI', options['env'])
        self.assertEqual(options['env']['RESUMEOPS_GPU_GATE'], str(laptop.project / '.resumeops-gpu'))
        self.assertEqual([str(arg) for arg in args[1:4]], ['-m', 'resume_bot', 'run'])
        for relative in auto_deploy.ACCEPTANCE_INPUTS:  # the shipped inputs are fictional people
            profile = json.loads((ROOT / relative).read_text(encoding='utf-8'))
            self.assertTrue(profile['email'].endswith('@example.com'), relative)


class StageTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(remove, self.folder)

    def test_stage_needs_the_full_sha_and_a_pull_request_number(self):
        for sha, pr in (('4900b99', 1), ('g' * 40, 1), ('a' * 40, 0), ('a' * 40, 'x')):
            with self.assertRaises(SystemExit):
                stager.stage(sha, pr, self.folder)
        self.assertEqual(list((self.folder / 'pending').glob('*')), [])

    def test_one_release_at_a_time(self):
        first = stager.stage('A' * 40, '12', self.folder)
        self.assertEqual(json.loads(first.read_text(encoding='utf-8'))['sha'], 'a' * 40)
        with self.assertRaises(SystemExit) as refused:
            stager.stage('b' * 40, 13, self.folder)
        self.assertIn('already pending', str(refused.exception))
        self.assertEqual([path.name for path in (self.folder / 'pending').glob('*')], [first.name])

    def test_an_invalid_record_is_rejected_without_running(self):
        (self.folder / 'pending').mkdir()
        bad = self.folder / 'pending' / 'bad.json'
        bad.write_text('{"sha": "4900b99", "pr": 1}', encoding='utf-8')
        ran = []
        result = auto_deploy.process_stage(self.folder, bad, pipeline=lambda *a: ran.append(a))
        self.assertTrue(result.startswith('rejected'))
        self.assertEqual(ran, [])
        self.assertFalse(bad.exists())


class WorkflowTests(unittest.TestCase):
    def test_the_pipeline_waits_for_every_job_of_the_checks_workflow(self):
        workflow = (ROOT / '.github' / 'workflows' / 'checks.yml').read_text(encoding='utf-8')
        jobs = re.findall(r'(?m)^  ([a-z][a-z-]*):\s*$', workflow.split('\njobs:\n', 1)[1])
        parts = re.search(r'part: \[([^\]]+)\]', workflow).group(1).replace(' ', '').split(',')
        expected = {job for job in jobs if job != 'checks'} | {f'checks ({part})' for part in parts}
        self.assertEqual(set(auto_deploy.REQUIRED_CHECKS), expected)
        self.assertEqual(len(auto_deploy.REQUIRED_CHECKS), 6)

    def test_agents_md_describes_the_installed_pipeline(self):
        agents = (ROOT / 'AGENTS.md').read_text(encoding='utf-8')
        for name in ('stage.py', 'Install-ResumeOpsAutoDeploy.ps1', 'RESULT: deployed', 'ResumeOps Auto Deploy',
                     'dashboard_restarted', 'watcher_restarted', '.restart'):
            self.assertIn(name, agents)
        source = (ROOT / 'deploy' / 'auto_deploy.py').read_text(encoding='utf-8')
        self.assertNotIn('Stop-Process', source)  # no process is stopped from the pipeline (see restart_dashboard)
        for name in ('stage.py', 'auto_deploy.py', 'Invoke-Restic.ps1', 'Install-ResumeOpsAutoDeploy.ps1'):
            self.assertTrue((ROOT / 'deploy' / name).is_file(), name)


if __name__ == '__main__':
    unittest.main()
