"""Queued rate limiter — drain work at a fixed rate instead of rejecting.

The mirror image of a 429 limiter: instead of rejecting excess work, queue
it and let a worker thread consume it at the configured rate. This is the
right shape for batch jobs, webhook senders, and outbound API clients —
anywhere the work must eventually happen. For inbound API requests, reject
with 429 instead; queuing user-facing requests just hides overload behind
latency.

Usage:
    limiter = QueuedRateLimiter(rate=5, capacity=5)
    limiter.submit(payload, callback=send_webhook)
    ...
    limiter.stop()
"""
import queue
import threading

from per_key_token_bucket import TokenBucket

_STOP = object()


class QueuedRateLimiter:
    def __init__(self, rate: float, capacity: int, max_queue: int = 100):
        self._bucket = TokenBucket(rate, capacity)
        self._queue = queue.Queue(maxsize=max_queue)
        self._worker = threading.Thread(target=self._process, daemon=True)
        self._worker.start()

    def _process(self) -> None:
        while True:
            item = self._queue.get()
            if item is _STOP:
                self._queue.task_done()
                return
            self._bucket.consume(1)
            item["callback"](item["request"])
            self._queue.task_done()

    def submit(self, request, callback) -> bool:
        """Queue a unit of work. Returns False if the queue is full —
        a full queue is the backpressure signal, don't ignore it."""
        try:
            self._queue.put_nowait({"request": request, "callback": callback})
            return True
        except queue.Full:
            return False

    def stop(self) -> None:
        """Drain queued work and shut the worker down."""
        self._queue.put(_STOP)
        self._worker.join()


if __name__ == "__main__":
    processed = []
    limiter = QueuedRateLimiter(rate=50, capacity=5)
    for i in range(3):
        limiter.submit(i, callback=processed.append)
    limiter.stop()
    print(processed)  # [0, 1, 2]
