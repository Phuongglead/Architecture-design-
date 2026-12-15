"""Job-queue subsystem: the enqueue side of the durable job pipeline.

The ``jobs`` table is the source of truth; a queue only carries the hint "job N
is ready" to whatever runs it. A worker also reconciles the table on a timer,
so a dropped message never strands a job (NFR-REL-01).

* ``InProcessJobQueue`` (default) — runs the job on a daemon thread.
* ``SynchronousJobQueue`` — runs it inline; used by tests.
* ``RedisJobQueue`` — ``RPUSH`` onto a list consumed by ``worker.py``.

The queue is given the dispatcher (``JobProcessor.dispatch``) by the
composition root, so it does not import the application layer.
"""
from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from collections.abc import Callable

REDIS_QUEUE_KEY = "ai_lecturer:jobs:queued"

Dispatcher = Callable[[int], None]


class IJobQueue(ABC):
    @abstractmethod
    def enqueue(self, job_id: int) -> None: ...


class InProcessJobQueue(IJobQueue):
    def __init__(self, dispatch: Dispatcher) -> None:
        self._dispatch = dispatch

    def enqueue(self, job_id: int) -> None:
        threading.Thread(target=self._dispatch, args=(job_id,), name=f"job-{job_id}", daemon=True).start()


class SynchronousJobQueue(IJobQueue):
    def __init__(self, dispatch: Dispatcher) -> None:
        self._dispatch = dispatch

    def enqueue(self, job_id: int) -> None:
        self._dispatch(job_id)


class RedisJobQueue(IJobQueue):
    def __init__(self, url: str) -> None:
        import redis  # optional dependency, only needed when broker_url=redis://

        self._client = redis.Redis.from_url(url)

    def enqueue(self, job_id: int) -> None:
        self._client.rpush(REDIS_QUEUE_KEY, str(job_id))
