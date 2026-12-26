"""In-memory token bucket for single-process development and tests.

The lock matters: Flask's dev server and most WSGI servers are threaded, and
read-modify-write on the bucket is not atomic even inside one process. What
the lock cannot fix is a second process: each worker keeps its own buckets, so
N workers multiply the effective limit by N. See evidence/multiworker.json.
"""

import threading
import time


class MemoryTokenBucket:
    def __init__(self, capacity, refill_rate):
        self.capacity = capacity
        self.refill_rate = refill_rate
        self._buckets = {}
        self._lock = threading.Lock()

    def check(self, identity, cost=1):
        now = time.monotonic()
        with self._lock:
            tokens, ts = self._buckets.get(identity, (float(self.capacity), now))
            tokens = min(self.capacity, tokens + (now - ts) * self.refill_rate)
            allowed = tokens >= cost
            if allowed:
                tokens -= cost
            self._buckets[identity] = (tokens, now)
            return allowed
