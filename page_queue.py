"""Bounded page inspection admission. Keeps queued HTML out of the URL thread pool."""

import asyncio
from concurrent.futures import ThreadPoolExecutor


class PageAdmissionError(Exception):
    def __init__(self, reason, message, retry_after=3):
        super().__init__(message)
        self.reason = reason
        self.retry_after = retry_after


class PageQueue:
    def __init__(self, workers=4, max_waiting=32, wait_timeout=10):
        if workers < 1 or max_waiting < 0 or wait_timeout <= 0:
            raise ValueError("Invalid page queue settings")
        self.workers = workers
        self.max_waiting = max_waiting
        self.wait_timeout = wait_timeout
        self.pending = self.active = self.completed = self.rejected = 0
        self.slots = asyncio.Semaphore(workers)
        self.executor = ThreadPoolExecutor(
            max_workers=workers, thread_name_prefix="phishlens-page"
        )

    def status(self):
        # No URLs, HTML, source addresses or other user data in counters.
        return dict(
            active=self.active,
            waiting=self.pending - self.active,
            capacity=self.workers,
            maxWaiting=self.max_waiting,
            completed=self.completed,
            rejected=self.rejected,
        )

    def _complete(self, future):
        self.active -= 1
        self.pending -= 1
        self.completed += 1
        self.slots.release()
        # Retrieve any error even if the original caller disconnected.
        if not future.cancelled():
            future.exception()

    async def run(self, fn, *args):
        if self.pending >= self.workers + self.max_waiting:
            self.rejected += 1
            raise PageAdmissionError(
                "queue_full",
                "The page inspection queue is full. Try again shortly or use a saved HTML copy.",
            )
        self.pending += 1
        acquired = submitted = False
        try:
            try:
                await asyncio.wait_for(self.slots.acquire(), self.wait_timeout)
            except TimeoutError:
                self.rejected += 1
                raise PageAdmissionError(
                    "queue_timeout",
                    "The page inspection queue wait exceeded its limit. Try again shortly.",
                ) from None
            acquired = True
            self.active += 1
            future = asyncio.get_running_loop().run_in_executor(
                self.executor, fn, *args
            )
            submitted = True
            future.add_done_callback(self._complete)
            # A disconnected HTTP client must not release a still-running worker.
            return await asyncio.shield(future)
        finally:
            if not submitted:
                self.pending -= 1
                if acquired:
                    self.active -= 1
                    self.slots.release()

    def close(self):
        self.executor.shutdown(wait=True, cancel_futures=False)
