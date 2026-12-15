"""Event bus (Observer pattern).

Aggregates record domain events; after a use case changes state, the
controller publishes them here and every subscriber reacts inside the same
unit of work. Publishers never know who listens: adding e-mail alerts later
means subscribing one more handler, not touching the use cases.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable

from sqlalchemy.orm import Session

Handler = Callable[[object, Session], None]


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[type, list[Handler]] = defaultdict(list)

    def subscribe(self, event_type: type, handler: Handler) -> None:
        self._subscribers[event_type].append(handler)

    def publish(self, events: Iterable[object], db: Session) -> None:
        for event in events:
            for handler in self._subscribers.get(type(event), []):
                handler(event, db)

    def publish_from(self, db: Session, *sources: object) -> None:
        """Publish whatever events the given aggregates have recorded."""
        for source in sources:
            pull = getattr(source, "pull_events", None)
            if pull is not None:
                self.publish(pull(), db)
