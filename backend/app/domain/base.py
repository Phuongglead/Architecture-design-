"""Shared pieces of the domain layer: the ORM base, clock, and domain events."""
from __future__ import annotations

from datetime import datetime, timezone

from app.core.database import Base

__all__ = ["Base", "utcnow", "EventSource"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EventSource:
    """Mixin for aggregates that raise domain events.

    A state change records an event on the entity; the controller that ran the
    use case pulls the events after the change and hands them to the event bus
    (Observer), so the entity never knows who listens. ORM-loaded instances skip
    ``__init__``, hence the lazily created list.
    """

    def _record(self, event: object) -> None:
        self.__dict__.setdefault("_pending_events", []).append(event)

    def pull_events(self) -> list[object]:
        return self.__dict__.pop("_pending_events", [])
