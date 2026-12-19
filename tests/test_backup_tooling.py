"""The ResumeOps data backup (deploy/backup): what it covers, the off-site mirror guard, and the restore check.

The 3 Dec 2026 Windows reset lost every ResumeOps record that was not in Git: the old backup's key had not been saved,
and the local configuration, the automation database and the private outputs went with it.
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy' / 'backup'))
import restore_check  # noqa: E402
import resumeops_backup  # noqa: E402


def database(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute('CREATE TABLE automation (id TEXT)')
        connection.executemany('INSERT INTO automation VALUES (?)', [(str(n),) for n in range(rows)])


def write(path, text, when=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    if when is not None:
        os.utime(path, (when, when))


class CoverageTests(unittest.TestCase):
    def test_everything_production_needs_outside_git_is_backed_up(self):
        home = resumeops_backup.HOME
        covered = [resumeops_backup.DATA_ROOT, *resumeops_backup.EXTRA]
        for path in (home / 'AI_Resume_Builder_v2_Windows', home / 'ResumeOpsDashboard', home / '.cloudflared',
                     home / 'ResumeOpsRecovery', resumeops_backup.BASE / 'config.json'):
            self.assertIn(path, covered)
        data, dashboard = resumeops_backup.DATA_ROOT, resumeops_backup.DASHBOARD
        kept = [data / 'inbox' / 'candidate.json', data / 'output' / 'Asha' / 'rev' / 'resume.pdf',
                data / 'approvals' / 'a.json', data / 'inbox-private' / 'job.json',
                data / 'output-private' / 'private-ab' / 'result.json', data / '.resumeops-turnstile.json',
                dashboard / 'dashboard-config.json', dashboard / 'release-state.json',
                dashboard / 'releases' / 'live-4900b99' / 'index.html', dashboard / 'deploy' / 'history' / 'run.json',
                home / '.cloudflared' / 'resumeops-rtx.token']
        for path in kept:
            self.assertFalse(restore_check.excluded(path), path)
        # Code that is on GitHub, environments rebuilt from requirements.txt, and live databases (copied consistently
        # into staging instead).
        left_out = [data / '.venv' / 'python.exe', data / '.git' / 'HEAD', data / '.claude' / 'worktrees' / 'x' / 'a.py',
                    dashboard / '.venv' / 'python.exe', dashboard / 'deploy' / 'work' / 'export.zip',
                    data / '.resumeops-automation.sqlite3', data / 'resume_bot' / '__pycache__' / 'a.pyc',
                    home / '.cloudflared' / 'cloudflared-user.log']
        for path in left_out:
            self.assertTrue(restore_check.excluded(path), path)

    def test_databases_are_copied_consistently_and_only_the_real_ones(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'data'
            database(root / '.resumeops-automation.sqlite3', 3)
            database(root / 'nested' / 'other.sqlite3', 1)
            (root / 'empty.sqlite3').write_bytes(b'')
            database(root / '.venv' / 'lib.sqlite3', 1)
            database(root / '.claude' / 'worktrees' / 'w' / '.resumeops-automation.sqlite3', 1)
            staging = Path(directory) / 'staging'
            self.assertEqual(resumeops_backup.stage_databases(root, staging), 2)
            copies = sorted(str(path.relative_to(staging)) for path in staging.rglob('*.bak'))
            self.assertEqual(copies, ['.resumeops-automation.sqlite3.bak', str(Path('nested') / 'other.sqlite3.bak')])
            self.assertEqual(restore_check.row_counts(staging / '.resumeops-automation.sqlite3.bak'), {'automation': 3})


class MirrorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name) / 'repo'
        self.mirror = Path(directory.name) / 'OneDrive' / 'ResumeOpsBackup'
        write(self.repo / 'config', 'repository A')

    def mirror_with(self, run):
        with patch.object(resumeops_backup.subprocess, 'run', run):
            resumeops_backup.mirror_repository(self.repo, self.mirror)

    def test_the_same_repository_is_mirrored(self):
        write(self.mirror / 'config', 'repository A')
        calls = []
        self.mirror_with(lambda arguments, **kwargs: calls.append(arguments) or type('R', (), {'returncode': 1})())
        self.assertEqual(calls[0][:4], ['robocopy', str(self.repo), str(self.mirror), '/MIR'])

    def test_a_first_mirror_goes_to_an_empty_or_new_folder(self):
        calls = []
        self.mirror_with(lambda arguments, **kwargs: calls.append(arguments) or type('R', (), {'returncode': 0})())
        self.assertEqual(len(calls), 1)

    def test_a_new_repository_never_replaces_the_off_site_copy(self):
        # After a Windows reset: a fresh local repository, while OneDrive still holds the only copy of the old one.
        write(self.mirror / 'config', 'repository B')
        write(self.mirror / 'snapshots' / 'old', 'the only copy')

        def robocopy(arguments, **kwargs):
            raise AssertionError('robocopy /MIR would have deleted the off-site backup')

        with self.assertRaisesRegex(RuntimeError, 'different backup repository'):
            self.mirror_with(robocopy)
        self.assertEqual((self.mirror / 'snapshots' / 'old').read_text(encoding='utf-8'), 'the only copy')

    def test_a_folder_holding_other_files_is_not_replaced(self):
        write(self.mirror / 'notes.txt', 'someone else\'s file')
        with self.assertRaisesRegex(RuntimeError, 'holds other files'):
            self.mirror_with(lambda *args, **kwargs: None)

    def test_a_failed_copy_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, 'robocopy 8'):
            self.mirror_with(lambda arguments, **kwargs: type('R', (), {'returncode': 8})())


class LocalOnlyTests(unittest.TestCase):
    """OneDrive is not required (the operator, 19 Dec 2026): the repository stays on the laptop, the installer sets up
    no copy elsewhere unless it is given -Mirror, and the routine checks need only the local restore drill."""

    def test_an_hourly_backup_without_a_mirror_completes_and_copies_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'config.json').write_text('{}', encoding='utf-8')
            summary = json.dumps({'message_type': 'summary', 'snapshot_id': 'dd121126' + '0' * 56})
            ran = []

            def restic(*args):
                ran.append(args[0])
                return summary + '\n' if args[0] == 'backup' else ''

            def mirror(*args):
                raise AssertionError('the repository was copied although no mirror is set')

            with patch.multiple(resumeops_backup, BASE=base, STATUS=base / 'status.json',
                                LOG=base / 'logs' / 'backup.log', restic=restic, stage_databases=lambda *args: 2,
                                mirror_repository=mirror), patch.dict(os.environ, {'RESTIC_PASSWORD': 'test-only'}):
                resumeops_backup.main()
            status = json.loads((base / 'status.json').read_text(encoding='utf-8'))
            self.assertEqual((status['snapshot'], status['last_error']), ('dd121126', None))
            self.assertNotIn('last_mirror', status)
            self.assertEqual(ran, ['backup', 'forget', 'check'])  # the daily prune and check run without a mirror too
            self.assertNotIn('mirror', (base / 'logs' / 'backup.log').read_text(encoding='utf-8'))

    @staticmethod
    def code(name):
        text = (ROOT / 'deploy' / 'backup' / name).read_text(encoding='utf-8')
        return '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('#'))

    @staticmethod
    def naming_onedrive(text):
        return [line.strip() for line in text.splitlines() if 'onedrive' in line.lower()]

    def test_no_backup_script_points_at_onedrive(self):
        for name in ('Install-ResumeOpsBackup.ps1', 'Test-BackupKey.ps1', 'Restore-ResumeOpsBackup.ps1',
                     'ResumeOps-Backup.ps1'):
            self.assertEqual(self.naming_onedrive(self.code(name)), [], name)
        # A copy elsewhere is the operator's choice: -Mirror has no default.
        self.assertRegex(self.code('Install-ResumeOpsBackup.ps1'), r'param\(\s*\[string\]\$Mirror\s*\)')

    def test_the_routine_checks_and_recovery_need_no_onedrive(self):
        guide = (ROOT / 'docs' / 'DISASTER_RECOVERY.md').read_text(encoding='utf-8')
        routine = guide.split('## Routine checks', 1)[1].split('\n## ', 1)[0]
        self.assertIn('Restore-ResumeOpsBackup.ps1 -Drill', routine)  # the monthly local drill stays
        self.assertEqual(self.naming_onedrive(routine), [])
        recovery = guide.split('## Recover after a Windows reset', 1)[1].split('\n## ', 1)[0]
        self.assertEqual(self.naming_onedrive(recovery), [])
        agents = (ROOT / 'AGENTS.md').read_text(encoding='utf-8')
        self.assertEqual(self.naming_onedrive(agents), [])
        self.assertIn('monthly restore drill', agents)


class RestoreCheckTests(unittest.TestCase):
    """A restored snapshot (C:\\Users\\<account> subtree) compared with a live home folder."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name) / 'home'
        self.restored = Path(directory.name) / 'restored'
        data = self.home / 'AI_Resume_Builder_v2_Windows'
        patcher = patch.object(restore_check, 'EXCLUDES', [str(data / '.venv'), str(data / '.git'), '__pycache__',
                                                           '*.sqlite3', '*.sqlite3-journal'])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.taken = time.time() - 3600
        before, after = self.taken - 600, self.taken + 600
        # Live: one unchanged file, one edited after the snapshot, one deleted since, one the snapshot missed,
        # one created after the snapshot, and the automation database with one more job than the backup's copy.
        for relative, text, when in (('output/Asha/rev/resume.pdf', 'pdf', before),
                                     ('inbox/.resume-bot-state.json', 'new state', after),
                                     ('approvals/missed.json', 'never backed up', before),
                                     ('inbox/new.json', 'after the snapshot', after)):
            write(data / relative, text, when)
        write(data / '.venv' / 'python.exe', 'environment', before)
        database(data / '.resumeops-automation.sqlite3', 5)
        os.utime(data / '.resumeops-automation.sqlite3', (before, before))
        restored_data = self.restored / 'AI_Resume_Builder_v2_Windows'
        for relative, text in (('output/Asha/rev/resume.pdf', 'pdf'), ('inbox/.resume-bot-state.json', 'old state'),
                               ('output/Ravi/rev/resume.pdf', 'deleted since')):
            write(restored_data / relative, text, before)
        database(self.restored / 'ResumeOpsBackup' / 'staging' / '.resumeops-automation.sqlite3.bak', 4)
        taken = datetime.fromtimestamp(self.taken, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')
        self.snapshot = {'short_id': 'abcdef12', 'time': taken + '789Z',  # restic writes nanoseconds
                         'paths': [str(data), str(self.home / 'ResumeOpsBackup' / 'staging')]}

    def test_each_file_is_classified_and_the_missed_file_is_reported(self):
        report = restore_check.compare(self.restored, self.home, self.snapshot)
        data = 'AI_Resume_Builder_v2_Windows'
        self.assertEqual(report['identical'], [str(Path(data, 'output/Asha/rev/resume.pdf'))])
        self.assertEqual(report['changed_since'], [str(Path(data, 'inbox/.resume-bot-state.json'))])
        self.assertEqual(report['missing_live'], [str(Path(data, 'output/Ravi/rev/resume.pdf'))])
        self.assertEqual(report['not_in_backup'], [str(Path(data, 'approvals/missed.json'))])
        self.assertEqual(report['differs'], [])
        self.assertEqual(report['databases'], {'.resumeops-automation.sqlite3': {'backup': {'automation': 4},
                                                                                 'live': {'automation': 5}}})
        self.assertEqual(report['database_missing_in_backup'], [])

    def test_a_complete_backup_passes(self):
        (self.home / 'AI_Resume_Builder_v2_Windows' / 'approvals' / 'missed.json').unlink()
        report = restore_check.compare(self.restored, self.home, self.snapshot)
        self.assertEqual((report['not_in_backup'], report['database_missing_in_backup']), ([], []))

    def test_a_database_the_backup_lacks_is_reported(self):
        (self.restored / 'ResumeOpsBackup' / 'staging' / '.resumeops-automation.sqlite3.bak').unlink()
        report = restore_check.compare(self.restored, self.home, self.snapshot)
        self.assertEqual(report['database_missing_in_backup'], ['.resumeops-automation.sqlite3'])

    def test_apply_copies_back_only_what_is_missing_and_never_overwrites(self):
        data = self.home / 'AI_Resume_Builder_v2_Windows'
        report = restore_check.compare(self.restored, self.home, self.snapshot)
        self.assertEqual(restore_check.apply(report, self.restored, self.home), {'files': 1, 'databases': 0})
        self.assertEqual((data / 'output/Ravi/rev/resume.pdf').read_text(encoding='utf-8'), 'deleted since')
        self.assertEqual((data / 'inbox/.resume-bot-state.json').read_text(encoding='utf-8'), 'new state')
        self.assertEqual(restore_check.row_counts(data / '.resumeops-automation.sqlite3'), {'automation': 5})

    def test_apply_restores_a_database_only_where_the_live_one_is_missing_or_empty(self):
        data = self.home / 'AI_Resume_Builder_v2_Windows'
        (data / '.resumeops-automation.sqlite3').unlink()
        (data / '.resumeops-automation.sqlite3').write_bytes(b'')  # as after a reset: recreated empty
        report = restore_check.compare(self.restored, self.home, self.snapshot)
        self.assertEqual(report['databases']['.resumeops-automation.sqlite3']['live'], None)
        self.assertEqual(restore_check.apply(report, self.restored, self.home)['databases'], 1)
        self.assertEqual(restore_check.row_counts(data / '.resumeops-automation.sqlite3'), {'automation': 4})

    def test_the_command_line_reports_and_fails_on_lost_data(self):
        snapshot = self.home.parent / 'snapshot.json'
        snapshot.write_text(json.dumps(self.snapshot), encoding='utf-8')
        with patch.object(sys, 'argv', ['restore_check.py', str(self.restored), str(snapshot), '--home',
                                        str(self.home)]), patch('builtins.print') as printed:
            self.assertEqual(restore_check.main(), 1)
        output = '\n'.join(' '.join(map(str, call.args)) for call in printed.call_args_list)
        self.assertIn('LIVE FILES THE BACKUP LACKS', output)
        self.assertIn('missed.json', output)
        self.assertNotIn('never backed up', output)  # paths and counts only, never contents

    def test_restic_snapshot_times_are_read(self):
        self.assertEqual(restore_check.snapshot_time('2026-12-08T12:35:01.123456789+05:30'),
                         restore_check.snapshot_time('2026-12-08T07:05:01.123456Z'))


def long_form(path):
    """The test's own way to create and remove files past 260 characters on Windows while long paths are off."""
    return Path('\\\\?\\' + os.path.abspath(path)) if os.name == 'nt' else Path(path)


class LongRestoredPathTests(unittest.TestCase):
    """The drill restores into %TEMP%\\resumeops-restore-<time>. On 19 Dec 2026 that pushed a candidate's
    approvals\\private-<hash>-<hash>\\<file>.json to 282 characters, against 229 on the live side. With Windows long
    paths off (LongPathsEnabled = 0, as on the production laptop), the check did not see those three files, so a
    complete backup was reported as lacking them. Where long paths work (Linux, or Windows with them on), these tests
    pass either way."""

    def setUp(self):
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, long_form(base), True)
        self.home = base / 'h'
        half = max(8, (163 - len(str(self.home))) // 2)  # the live path stays under 260 characters, as in production
        self.relative = Path('AI_Resume_Builder_v2_Windows', 'approvals', f'private-{"a" * half}-{"b" * half}',
                             'c' * 32 + '.json')
        pad = max(1, 300 - len(str(base)) - len(str(self.relative)) - len('resumeops-restore-') - 2)
        self.restored = base / ('resumeops-restore-' + 'r' * pad)
        self.live, self.copy = self.home / self.relative, self.restored / self.relative
        self.assertLess(len(str(self.live)), 260)
        self.assertGreater(len(str(self.copy)), 260)
        patcher = patch.object(restore_check, 'EXCLUDES', ['__pycache__', '*.sqlite3'])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.taken = time.time() - 3600
        write(long_form(self.copy), 'approval', self.taken - 600)
        taken = datetime.fromtimestamp(self.taken, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')
        self.snapshot = {'short_id': 'abcdef12', 'time': taken + 'Z',
                         'paths': [str(self.home / 'AI_Resume_Builder_v2_Windows')]}

    def test_a_restored_file_past_260_characters_is_compared(self):
        write(long_form(self.live), 'approval', self.taken - 600)
        report = restore_check.compare(self.restored, self.home, self.snapshot)
        self.assertEqual(report['identical'], [str(self.relative)])
        self.assertEqual(report['not_in_backup'], [])

    def test_apply_copies_back_a_file_from_past_260_characters(self):
        report = restore_check.compare(self.restored, self.home, self.snapshot)
        self.assertEqual(report['missing_live'], [str(self.relative)])
        self.assertEqual(restore_check.apply(report, self.restored, self.home), {'files': 1, 'databases': 0})
        self.assertEqual(self.live.read_text(encoding='utf-8'), 'approval')


if __name__ == '__main__':
    unittest.main()
