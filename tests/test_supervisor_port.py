"""A release must not be refused because the dashboard the supervisor just stopped still holds the port.

Sandbox drill, 7 Dec 2026: twice, right after a promotion stopped the old release, the supervisor found its port still
answering ("Loopback port 18870 is already occupied"), counted the healthy new release as a failed start and rolled the
upgrade back; the release pipeline then rolled the whole deploy back. On Windows taskkill only starts the termination
of the dashboard's process tree, and stop() waited for the venv launcher alone, not for the server that holds the port.

A listener the supervisor did not start is still refused, and it is no reason to roll the active release back: no
release can start while it answers (7 Dec 2026 02:08, a second supervisor beside the running one)."""
import os
import socket
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import dashboard_supervisor as supervisor  # noqa: E402

REAL_SLEEP = time.sleep


class Stop(Exception):
    pass


class Dashboard:
    """A started release. ``listening`` keeps a real socket on the port, as the dashboard's server does."""

    def __init__(self, name, port, listening):
        self.name = name
        self.pid = 1
        self.returncode = None
        self.socket = None
        if listening:
            self.socket = socket.socket()
            self.socket.bind(('127.0.0.1', port))
            self.socket.listen(64)

    def poll(self):
        return None


def free_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


class PromotionTests(unittest.TestCase):
    def setUp(self):
        self.port = free_port()
        self.sockets = []
        self.timers = []

    def tearDown(self):
        for timer in self.timers:
            timer.cancel()
            timer.join()
        for sock in self.sockets:
            sock.close()

    def run_service(self, states, release_after, loops=2, matches=True):
        """Run service() for ``loops`` supervisor cycles. Each later read() returns the next state (the last one
        repeats). Stopping a dashboard releases its port ``release_after`` seconds later (None: never), as a server
        whose process is still being torn down does. Returns the states written and the releases spawned."""
        states = iter(states)
        current = {}
        writes, spawned, cycles = [], [], []
        self.polls = 0

        def read(path):
            current.update(next(states, current))
            return dict(current)

        def spawn(name, port, config, output):
            dashboard = Dashboard(name, port, listening=not spawned)  # the first release holds the port
            if dashboard.socket:
                self.sockets.append(dashboard.socket)
            spawned.append(name)
            return dashboard

        def stop(process):
            if process is not None and process.socket and release_after is not None:
                timer = threading.Timer(release_after, process.socket.close)
                self.timers.append(timer)
                timer.start()

        def sleep(seconds):
            if seconds < 1:  # port_free() polling
                self.polls += 1
                REAL_SLEEP(seconds)
                return
            cycles.append(seconds)
            if len(cycles) >= loops:
                raise Stop()

        with patch.object(supervisor, 'read', side_effect=read), \
                patch.object(supervisor, 'write', side_effect=lambda path, value: writes.append(value)), \
                patch.object(supervisor, 'release', return_value=ROOT), \
                patch.object(supervisor, 'spawn', side_effect=spawn), \
                patch.object(supervisor, 'health'), \
                patch.object(supervisor, 'stop', side_effect=stop), \
                patch.object(supervisor, 'matches_watcher', return_value=matches), \
                patch.object(supervisor.logging, 'exception'), \
                patch.object(supervisor.time, 'sleep', side_effect=sleep):
            try:
                supervisor.service(self.port, {}, None)
            except Stop:
                pass
        return writes, spawned

    def test_promotion_waits_for_the_stopped_dashboard_to_release_the_port(self):
        writes, spawned = self.run_service(
            [{'active': 'live-old', 'previous': None},
             {'active': 'live-old', 'previous': None, 'pending': 'live-new'}],
            release_after=1.0)
        self.assertEqual(spawned, ['live-old', 'live-new'])
        self.assertEqual(writes, [{'active': 'live-new', 'previous': 'live-old'}])

    def test_a_port_still_held_after_the_bounded_wait_refuses_the_upgrade(self):
        with patch.object(supervisor, 'PORT_RELEASE_SECONDS', 0.6):
            writes, spawned = self.run_service(
                [{'active': 'live-old', 'previous': None},
                 {'active': 'live-old', 'previous': None, 'pending': 'live-new'}],
                release_after=None)
        self.assertEqual(spawned, ['live-old'])
        self.assertEqual(writes, [{'active': 'live-old', 'previous': None}])

    def test_a_foreign_listener_is_refused_at_once_and_rolls_nothing_back(self):
        foreign = socket.socket()
        self.sockets.append(foreign)
        foreign.bind(('127.0.0.1', self.port))
        foreign.listen(64)
        writes, spawned = self.run_service([{'active': 'live-new', 'previous': 'live-old'}],
                                           release_after=None, loops=supervisor.START_FAILURES + 2)
        self.assertEqual(spawned, [])
        self.assertEqual(writes, [])  # no rollback to live-old: it could not start either
        self.assertEqual(self.polls, 0)  # nothing of the supervisor's was stopped, so nothing to wait for


@unittest.skipUnless(os.name == 'nt', 'the dashboard runs on Windows; stop() kills its tree with taskkill')
class StopTreeTests(unittest.TestCase):
    """stop() returns only when every process of the dashboard's tree has exited, not just the one it started."""

    PARENT = ('import subprocess, sys\n'
              'child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])\n'
              'print(child.pid, flush=True)\n'
              'child.wait()\n')

    def setUp(self):
        import ctypes
        from ctypes import wintypes
        self.kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        self.kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        self.kernel32.OpenProcess.restype = wintypes.HANDLE
        self.kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        self.kernel32.WaitForSingleObject.restype = wintypes.DWORD
        self.kernel32.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
        self.kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        # The base interpreter, so the tree is exactly parent -> child (a venv launcher would add a level).
        python = getattr(sys, '_base_executable', sys.executable)
        self.parent = subprocess.Popen([python, '-c', self.PARENT], stdout=subprocess.PIPE, text=True)
        child_pid = int(self.parent.stdout.readline())
        # SYNCHRONIZE | PROCESS_TERMINATE, opened now so the id cannot be reused while the test looks at it.
        self.child = self.kernel32.OpenProcess(0x00100000 | 0x0001, False, child_pid)
        self.assertTrue(self.child)
        self.timers = []

    def tearDown(self):
        for timer in self.timers:
            timer.cancel()
            timer.join()
        self.kernel32.TerminateProcess(self.child, 1)
        self.kernel32.CloseHandle(self.child)
        self.parent.kill()
        self.parent.wait()
        self.parent.stdout.close()

    def child_running(self):
        return self.kernel32.WaitForSingleObject(self.child, 0) != 0  # WAIT_OBJECT_0: exited

    def test_stop_waits_for_the_server_below_the_launcher(self):
        def taskkill(command, **kwargs):
            # As on the host: the launcher is gone at once, the server below it only a moment later.
            self.parent.kill()
            timer = threading.Timer(1.5, self.kernel32.TerminateProcess, (self.child, 1))
            self.timers.append(timer)
            timer.start()

        with patch.object(supervisor.subprocess, 'run', side_effect=taskkill):
            supervisor.stop(self.parent)
        self.assertFalse(self.child_running())

    def test_stop_kills_the_whole_tree(self):
        supervisor.stop(self.parent)
        self.assertFalse(self.child_running())


if __name__ == '__main__':
    unittest.main()
