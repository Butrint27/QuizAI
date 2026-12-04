from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException

_events = defaultdict(deque)
_lock = Lock()


def limit(key, maximum=10, window=60):
    now = monotonic()
    with _lock:
        for stale in list(_events):
            if not _events[stale] or _events[stale][-1] < now - window:
                del _events[stale]
        times = _events[key]
        while times and times[0] < now - window:
            times.popleft()
        if len(times) >= maximum:
            raise HTTPException(
                429,
                "Too many requests. Wait a minute and try again.",
                headers={"Retry-After": str(window)},
            )
        times.append(now)
