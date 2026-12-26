"""Observed execution events shared by dashboard preparation and the resume watcher."""
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from threading import RLock
import time

from . import cancellation

_active = ContextVar('resume_execution', default=None)

PREPARATION = (
    'submission', 'files', 'facts', 'role', 'draft', 'certifications', 'confirmation',
    'ranking', 'summary', 'experience', 'projects', 'skills', 'education', 'objective', 'language',
    'ai_verify', 'handoff',
)
BUILD = (
    'packet', 'build_claims', 'ats', 'latex', 'pdf', 'ats_standards', 'publish',
    'overleaf', 'remote_verify', 'verify', 'delivery',
)


class Execution:
    """Record each visit in execution order. Prior attempts and explicit skips remain visible."""
    def __init__(self, events=(), save=None, clock=time.time, monotonic=time.monotonic):
        self.events = deepcopy(list(events))
        self.save = save
        self.clock = clock
        self.monotonic = monotonic
        self.tick = None
        self.publish_lock = RLock()

    @property
    def current(self):
        if self.events and self.events[-1]['status'] in ('processing', 'awaiting_confirmation'):
            return self.events[-1]
        return None

    def publish(self):
        with self.publish_lock:
            if self.save:
                self.save(deepcopy(self.events))

    def finish(self, status='completed', reason=None, *, publish=True):
        row = self.current
        if row is None:
            return
        row.pop('ai_request', None)
        row['status'] = status
        if status == 'interrupted':
            row['interruption_detected'] = self.clock()
        else:
            row['ended'] = self.clock()
            if self.tick is not None:
                row['seconds'] = self.monotonic() - self.tick
            elif row.get('started') is not None:
                # Human review can span processes. Its endpoints are both persisted wall timestamps.
                row['seconds'] = max(0, row['ended'] - row['started'])
        if reason:
            row['reason'] = reason
        self.tick = None
        if publish:
            self.publish()

    def start(self, key, *, status='processing', publish=True):
        self.finish(publish=False)
        retries = sum(row['key'] == key and row['status'] in ('retrying', 'failed', 'interrupted', 'needs_input')
                      for row in self.events)
        self.events.append({'key': key, 'status': status, 'started': self.clock(),
                            'retries': retries, 'ai_requests': 0})
        self.tick = self.monotonic()
        if publish:
            self.publish()

    def skip(self, key, reason):
        if any(row['key'] == key and row['status'] in ('completed', 'skipped') for row in self.events):
            return
        self.finish(publish=False)
        self.events.append({'key': key, 'status': 'skipped', 'reason': reason})
        self.publish()


@contextmanager
def observe(execution):
    token = _active.set(execution)
    try:
        yield
    finally:
        _active.reset(token)


def stage(key):
    """The next step begins; a job cancelled during the last one stops here (Cancelled)."""
    execution = _active.get()
    if execution is not None:
        execution.start(key)
        cancellation.check()


def skip(key, reason):
    execution = _active.get()
    if execution is not None:
        execution.skip(key, reason)
        cancellation.check()


def active_stage():
    execution = _active.get()
    if execution is not None and execution.current is not None:
        return execution, execution.current
    return None


def ai_retry(reason):
    """An AI answer was refused and is asked again; a job cancelled meanwhile stops here, before the next request."""
    active = active_stage()
    if active:
        execution, row = active
        row['ai_retries'] = row.get('ai_retries', 0) + 1
        row['ai_retry_reason'] = reason
        execution.publish()
        cancellation.check()


def total(row, key, value):
    row[key] = row.get(key, 0) + value
