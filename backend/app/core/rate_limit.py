"""Bounded single-process limiter for the local application, not a distributed service."""

from collections import OrderedDict, deque
from threading import Lock
from time import monotonic


class AuthLimiter:
    def __init__(self, limit=10, window=60):
        self.limit = limit
        self.window = window
        self.entries = OrderedDict()
        self.lock = Lock()

    def allow(self, key: str) -> bool:
        now = monotonic()
        with self.lock:
            events = self.entries.setdefault(key, deque())
            while events and events[0] <= now - self.window:
                events.popleft()
            self.entries.move_to_end(key)
            while len(self.entries) > 5000:
                self.entries.popitem(last=False)
            if len(events) >= self.limit:
                return False
            events.append(now)
            return True
