"""Sliding one-minute request limit. In memory: a restart resets it."""
import threading
from collections import deque

WINDOW = 60


class Limiter:
    def __init__(self):
        self.hits, self.noted, self.lock = {}, {}, threading.Lock()

    def admit(self, key, limit, now):
        """Return (admitted, first_refusal_of_this_window). Refused requests do not extend the window."""
        with self.lock:
            hits = self.hits.setdefault(key, deque())
            while hits and hits[0] <= now - WINDOW:
                hits.popleft()
            if len(hits) < limit:
                hits.append(now)
                return True, False
            first = now - self.noted.get(key, -WINDOW) >= WINDOW
            if first:
                self.noted[key] = now
            return False, first
