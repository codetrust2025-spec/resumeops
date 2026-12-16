"""The supervisor must never leave the dashboard and the watcher on different resume_bot code.

Live, 27 Nov 2026: one failed start of the active release rolled the dashboard alone back to the previous release.
The watcher kept the newer code, automation_ready() stayed False, and every new resume sat at "Submission saved"
for five days with no error anywhere."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import dashboard_supervisor as supervisor  # noqa: E402


class Process:
    pid = 1
    returncode = None

    def poll(self):
        return None


class Stop(Exception):
    pass


def run_service(state, starts, sleeps, matches=True):
    """Run service() with ``starts`` as the outcomes of each listen() call, until ``sleeps`` sleeps have happened.
    Returns the states it wrote."""
    outcomes = iter(starts)
    writes = []
    slept = []

    def listen(name, port, config, output, port_wait=0):
        outcome = next(outcomes, None)
        if isinstance(outcome, Exception):
            raise outcome
        return Process()

    def sleep(seconds):
        slept.append(seconds)
        if len(slept) >= sleeps:
            raise Stop()

    with patch.object(supervisor, 'read', side_effect=lambda path: dict(state)), \
            patch.object(supervisor, 'write', side_effect=lambda path, value: writes.append(value)), \
            patch.object(supervisor, 'listen', side_effect=listen), \
            patch.object(supervisor, 'health'), \
            patch.object(supervisor, 'stop'), \
            patch.object(supervisor, 'matches_watcher', return_value=matches), \
            patch.object(supervisor.logging, 'exception'), \
            patch.object(supervisor.time, 'sleep', side_effect=sleep):
        try:
            supervisor.service(1, {}, None)
        except Stop:
            pass
    return writes


class StartFailureTests(unittest.TestCase):
    STATE = {'active': 'live-new', 'previous': 'live-old'}

    def test_a_transient_start_failure_retries_the_active_release(self):
        failed = RuntimeError('Startup failed: live-new, exit=1')
        writes = run_service(self.STATE, [failed, failed, None], sleeps=4)
        self.assertEqual(writes, [])

    def test_repeated_failures_roll_back_only_to_a_release_with_the_watchers_code(self):
        failed = RuntimeError('Startup failed: live-new, exit=1')
        writes = run_service(self.STATE, [failed] * 3, sleeps=3, matches=True)
        self.assertEqual(writes, [{'active': 'live-old', 'previous': None}])

    def test_no_rollback_to_a_release_whose_code_differs_from_the_watcher(self):
        failed = RuntimeError('Startup failed: live-new, exit=1')
        with patch.object(supervisor.logging, 'error') as error:
            writes = run_service(self.STATE, [failed] * 8, sleeps=8, matches=False)
        self.assertEqual(writes, [])
        error.assert_called_once()  # said once, not every five seconds

    def test_a_failed_upgrade_still_returns_to_the_active_release_at_once(self):
        failed = RuntimeError('Startup failed: live-next, exit=1')
        writes = run_service({**self.STATE, 'pending': 'live-next'}, [failed], sleeps=1)
        self.assertEqual(writes, [{'active': 'live-new', 'previous': 'live-old'}])


class WatcherCodeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.project = self.home / 'project'
        (self.project / 'resume_bot').mkdir(parents=True)
        (self.project / 'resume_bot' / 'generate.py').write_bytes(b'NEW = 1\n')
        (self.project / 'resume_bot' / 'profile.py').write_bytes(b'P = 1\n')
        self.config = {'project_root': str(self.project)}

    def tearDown(self):
        self.temp.cleanup()

    def bundle(self, name, files):
        folder = self.home / 'releases' / name
        for file in (*supervisor.REQUIRED, *supervisor.DASHBOARD):  # a complete dashboard release
            (folder / file).parent.mkdir(parents=True, exist_ok=True)
            (folder / file).write_text('x', encoding='utf-8')
        if files is not None:
            (folder / 'resume_bot').mkdir()
            for file, data in files.items():
                (folder / 'resume_bot' / file).write_bytes(data)

    def matches(self, name):
        with patch.object(supervisor, 'HOME', self.home):
            return supervisor.matches_watcher(name, self.config)

    def test_same_code_matches_even_with_windows_line_endings(self):
        self.bundle('live-same', {'generate.py': b'NEW = 1\r\n', 'profile.py': b'P = 1\r\n'})
        self.assertTrue(self.matches('live-same'))

    def test_older_code_does_not_match(self):
        self.bundle('live-old', {'generate.py': b'OLD = 1\n', 'profile.py': b'P = 1\n'})
        self.assertFalse(self.matches('live-old'))

    def test_a_release_without_its_own_resume_bot_uses_the_watchers(self):
        self.bundle('live-plain', None)
        self.assertTrue(self.matches('live-plain'))

    def test_a_missing_or_invalid_release_never_matches(self):
        self.assertFalse(self.matches('live-gone'))
        self.assertFalse(self.matches('../escape'))

    def test_fingerprint_is_the_watchers_own(self):
        sys.path.insert(0, str(ROOT))
        from resume_bot.pipeline import CODE
        self.assertEqual(supervisor.code_fingerprint(ROOT / 'resume_bot'), CODE)


if __name__ == '__main__':
    unittest.main()
