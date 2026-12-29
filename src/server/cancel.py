"""Cooperative cancellation for one in-flight Server request.

The HTTP layer registers an event for a caller-chosen cancelId.  Work that
opts in calls checkpoint(); the request is stopped at its next checkpoint and
answers 409 Operation cancelled.  Cancel is authenticated with the same token
that started the request and is intentionally handled before the service
lock, because the cancelled work is holding that lock.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import secrets
import threading

from src.i18n import tr

class Cancelled(Exception):
    pass

_current = ContextVar("server_cancel_event", default=None)

@contextmanager
def scope(event):
    token = _current.set(event)
    try:
        yield
    finally:
        _current.reset(token)

def checkpoint():
    event = _current.get()
    if event is not None and event.is_set():
        raise Cancelled()

class Cancellations:
    def __init__(self):
        self._lock = threading.Lock()
        self._active = {}

    def begin(self, token, key):
        if not key:
            return None
        if len(key) > 64 or not all(c.isalnum() or c in "._:-" for c in key):
            raise ValueError(tr("Refresh the page and start the operation again."))
        with self._lock:
            if key in self._active:
                raise ValueError(tr("This operation is already running. Wait for it to finish."))
            event = threading.Event()
            self._active[key] = (token, event)
            return event

    def cancel(self, token, key):
        with self._lock:
            item = self._active.get(key)
        if item is None or not isinstance(token, str) or not secrets.compare_digest(item[0], token):
            raise ValueError(tr("Unable to cancel this operation. Check its result before trying again."))
        item[1].set()
        return True

    def end(self, key):
        if not key:
            return
        with self._lock:
            self._active.pop(key, None)
