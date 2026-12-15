"""Standalone job worker — ``python -m app.infrastructure.messaging.worker``.

Runs the same ``JobProcessor.dispatch`` the in-process queue uses, but in its
own process so heavy work (extraction, generation, TTS) is isolated from the
API server. Two consumption paths are always active:

* Redis ``BLPOP`` (when ``broker_url`` is a redis URL) — low latency.
* A reconciliation poll of the ``jobs`` table every ``worker_poll_seconds`` —
  the safety net that picks up dropped messages and stranded jobs.
"""
from __future__ import annotations

import signal
import threading

from app.bootstrap import get_container
from app.infrastructure.messaging.job_queue import REDIS_QUEUE_KEY
from app.infrastructure.persistence.repositories import JobRepository

_stop = threading.Event()


def _on_signal(signum, frame) -> None:  # noqa: ANN001 - signal handler signature
    _stop.set()


def _poll_once() -> int:
    c = get_container()
    db = c.session_factory()
    try:
        ids = JobRepository(db).queued_ids()
    finally:
        db.close()
    for job_id in ids:
        if _stop.is_set():
            break
        c.processor.dispatch(job_id)
    return len(ids)


def _redis_loop(url: str) -> None:
    import redis

    client = redis.Redis.from_url(url)
    while not _stop.is_set():
        item = client.blpop(REDIS_QUEUE_KEY, timeout=1)
        if item is None:
            continue
        try:
            get_container().processor.dispatch(int(item[1]))
        except (TypeError, ValueError):
            continue


def main() -> None:
    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)
    c = get_container()
    url = c.settings.broker_url
    uses_redis = url.startswith(("redis://", "rediss://"))
    print(f"[worker] starting — queue={'redis' if uses_redis else 'poll-only'} poll={c.settings.worker_poll_seconds}s")

    c.processor.recover_pending()
    if uses_redis:
        threading.Thread(target=_redis_loop, args=(url,), name="redis-consumer", daemon=True).start()
    while not _stop.is_set():
        try:
            _poll_once()
        except Exception as e:  # noqa: BLE001 - the loop must survive a bad job
            print(f"[worker] poll error: {e}")
        _stop.wait(c.settings.worker_poll_seconds)
    print("[worker] stopped")


if __name__ == "__main__":
    main()
