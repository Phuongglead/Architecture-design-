"""Composition root: the one place that picks concrete subsystem implementations.

Every other module depends on interfaces (``ILLMService``, ``IFileStorage``,
``IJobQueue``, ``IMailService``, ``IRetriever``, ``ITextToSpeech``); this
``Container`` builds the implementations named by the settings and wires them
together. Tests call ``configure(...)`` to swap in a test database and a
synchronous job queue.
"""
from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from app.application.events import EventBus
from app.application.job_processor import IngestionHandler, JobProcessor, ScriptGenerationHandler
from app.application.notifications import NotificationSubscriber
from app.core.config import Settings, settings as default_settings
from app.core.database import SessionLocal
from app.infrastructure.ai.llm import ILLMService, create_llm_service
from app.infrastructure.ai.retriever import IRetriever, KeywordRetriever
from app.infrastructure.ai.tts import GroqTTSService, ITextToSpeech
from app.infrastructure.mail.mail_service import IMailService, create_mail_service
from app.infrastructure.messaging.job_queue import (
    IJobQueue,
    InProcessJobQueue,
    RedisJobQueue,
    SynchronousJobQueue,
)
from app.infrastructure.parsing.document_parser import TextChunker
from app.infrastructure.storage.file_storage import IFileStorage, create_file_storage


class Container:
    def __init__(
        self,
        settings: Settings,
        session_factory: Callable[[], Session] = SessionLocal,
        synchronous_jobs: bool = False,
    ) -> None:
        self.settings = settings
        self.session_factory = session_factory

        self.bus = EventBus()
        NotificationSubscriber(self.bus)

        self.llm: ILLMService = create_llm_service(settings)
        self.storage: IFileStorage = create_file_storage(settings)
        self.retriever: IRetriever = KeywordRetriever()
        self.mail: IMailService = create_mail_service(settings)
        self.tts: ITextToSpeech | None = (
            GroqTTSService(settings, self.storage) if settings.tts_provider == "groq" else None
        )

        self.processor = JobProcessor(
            session_factory,
            [
                IngestionHandler(self.storage, TextChunker()),
                ScriptGenerationHandler(self.llm, self.bus, self.tts),
            ],
            settings,
        )
        self.queue: IJobQueue = self._make_queue(synchronous_jobs)
        self.processor.bind_queue(self.queue)

    def _make_queue(self, synchronous: bool) -> IJobQueue:
        if synchronous:
            return SynchronousJobQueue(self.processor.dispatch)
        if self.settings.broker_url.startswith(("redis://", "rediss://")):
            return RedisJobQueue(self.settings.broker_url)
        return InProcessJobQueue(self.processor.dispatch)


_container: Container | None = None


def get_container() -> Container:
    global _container
    if _container is None:
        _container = Container(default_settings)
    return _container


def configure(**kwargs) -> Container:
    """Rebuild the container (tests: test DB session factory, synchronous jobs, ...)."""
    global _container
    kwargs.setdefault("settings", default_settings)
    _container = Container(**kwargs)
    return _container
