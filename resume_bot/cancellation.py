"""Stopping one job from another thread, at once, and without looking like a failure.

The dashboard's worker prepares one resume at a time and spends nearly all of that time waiting for Ollama: up to an
hour for the first token of a large model. ``Cancellation.cancel()`` ends the wait by shutting the request's own
connection down. Ollama sees its caller leave, stops generating and frees the model for the next job; no other request
or job is touched. The worker then raises ``Cancelled`` at its next step.

``Cancelled`` is a BaseException, like KeyboardInterrupt: several AI steps continue with verified text on any
Exception, and a cancelled job must never continue on a fallback, be retried, or be recorded as an Ollama failure.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import partial
from http.client import HTTPConnection, HTTPSConnection
from threading import Event, Lock
from urllib.request import HTTPHandler, HTTPSHandler, build_opener
import socket

_active = ContextVar('job_cancellation', default=None)


class Cancelled(BaseException):
    """This job was cancelled; its work stops here."""


class Cancellation:
    """The cancel signal of one running job."""
    def __init__(self):
        self._event = Event()
        self._lock = Lock()
        self._socket = None

    @property
    def cancelled(self):
        return self._event.is_set()

    def cancel(self):
        with self._lock:
            self._event.set()
            self._disconnect()

    def check(self):
        if self.cancelled:
            raise Cancelled()

    def wait(self, seconds):
        """Sleep up to ``seconds``; a cancellation ends the sleep at once (True)."""
        return self._event.wait(seconds)

    def open(self, request, timeout):
        """urlopen for this job: ``cancel()`` ends the request even while no byte has arrived yet."""
        self.check()
        return build_opener(_Handler(self), _SecureHandler(self)).open(request, timeout=timeout)

    def attach(self, connection):
        with self._lock:
            self._socket = connection
            if self.cancelled:  # cancelled while this connection was being made
                self._disconnect()

    def _disconnect(self):
        if self._socket is None:
            return
        try:
            # Not close(): shutdown is safe while another thread reads, and wakes that thread.
            self._socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass  # the request had already ended


class _Connection(HTTPConnection):
    def __init__(self, *args, cancellation, **kwargs):
        super().__init__(*args, **kwargs)
        self.cancellation = cancellation

    def connect(self):
        super().connect()
        self.cancellation.attach(self.sock)


class _Handler(HTTPHandler):
    def __init__(self, cancellation):
        super().__init__()
        self.cancellation = cancellation

    def http_open(self, request):
        return self.do_open(partial(_Connection, cancellation=self.cancellation), request)


class _SecureConnection(HTTPSConnection):
    def __init__(self, *args, cancellation, **kwargs):
        super().__init__(*args, **kwargs)
        self.cancellation = cancellation

    def connect(self):
        super().connect()
        self.cancellation.attach(self.sock)


class _SecureHandler(HTTPSHandler):
    """HTTPS (the free cloud models' APIs) with the same cancellation, and the default certificate checks."""

    def __init__(self, cancellation):
        super().__init__()
        self.cancellation = cancellation

    def https_open(self, request):
        return self.do_open(partial(_SecureConnection, cancellation=self.cancellation), request,
                            context=self._context)


@contextmanager
def cancellable(cancellation):
    """Work done in this block (on this thread) belongs to a job that ``cancellation`` can stop."""
    token = _active.set(cancellation)
    try:
        yield
    finally:
        _active.reset(token)


def active():
    return _active.get()


def check():
    """Raise Cancelled when the job this thread is working on was cancelled; nothing outside a job."""
    cancellation = _active.get()
    if cancellation is not None:
        cancellation.check()
