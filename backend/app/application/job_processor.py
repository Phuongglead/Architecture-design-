"""Background job processing (UC10 indexing, UC11 lecture generation).

Command pattern: each ``JobHandler`` encapsulates one kind of work; the
``JobProcessor`` owns the durable lifecycle (QUEUED → PROCESSING → DONE |
retry | FAILED) and picks the handler by ``job.type``. Handlers are idempotent,
so a duplicate delivery or a re-run after a crash is harmless (NFR-REL-01).
"""
from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.events import EventBus
from app.core.config import Settings
from app.domain import Chapter, DocumentChunk, Job, JobType, Slide
from app.domain.events import LectureGenerated
from app.infrastructure.ai import prompts
from app.infrastructure.ai.llm import ILLMService, LLMUnavailable
from app.infrastructure.ai.tts import ITextToSpeech
from app.infrastructure.messaging.job_queue import IJobQueue
from app.infrastructure.parsing.document_parser import DocumentParserFactory, TextChunker
from app.infrastructure.persistence.repositories import JobRepository, MaterialRepository
from app.infrastructure.storage.file_storage import IFileStorage

log = logging.getLogger("ai_lecturer.jobs")

_MAX_DECK_ATTEMPTS = 3  # quick in-call retries; job-level retries are separate (BR17)


class JobHandler(ABC):
    job_type: JobType

    @abstractmethod
    def handle(self, job: Job, db: Session) -> None:
        """Do the work; raise on failure. Must be safe to run again."""

    def on_failure(self, job: Job, db: Session) -> None:
        """Roll the owning entities back when the job gives up."""


class IngestionHandler(JobHandler):
    """UC10 «include»: extract text from each unindexed material, chunk, store."""

    job_type = JobType.INGESTION

    def __init__(self, storage: IFileStorage, chunker: TextChunker) -> None:
        self.storage = storage
        self.chunker = chunker

    def handle(self, job: Job, db: Session) -> None:
        pending = MaterialRepository(db).unindexed_for_chapter(job.chapter_id)
        if not pending:
            job.complete()
            db.commit()
            return
        job.report(20, "Extracting document text")
        db.commit()
        for i, material in enumerate(pending):
            material.start_indexing()
            db.commit()
            try:
                data = self.storage.read(material.file_path)
                text = DocumentParserFactory.for_file_type(material.file_type).extract_text(data)
            except Exception:  # noqa: BLE001 - an unreadable file indexes as empty
                log.exception("extraction failed for material %s", material.id)
                text = ""
            material.index(self.chunker.split(text))
            job.report(20 + int(70 * (i + 1) / len(pending)), "Indexing passages")
            db.commit()
        job.complete()
        db.commit()

    def on_failure(self, job: Job, db: Session) -> None:
        for m in MaterialRepository(db).unindexed_for_chapter(job.chapter_id):
            m.fail_indexing()


class ScriptGenerationHandler(JobHandler):
    """UC11 steps 4–7: ask the AI for a deck and replace the chapter's slides."""

    job_type = JobType.SCRIPT_GENERATION

    def __init__(self, llm: ILLMService, bus: EventBus, tts: ITextToSpeech | None = None) -> None:
        self.llm = llm
        self.bus = bus
        self.tts = tts

    def handle(self, job: Job, db: Session) -> None:
        chapter = db.get(Chapter, job.chapter_id)
        if chapter is None:
            raise ValueError("Chapter not found")
        course = chapter.course

        job.report(15, "Reading chapter materials")
        db.commit()
        material = "\n\n".join(
            db.scalars(
                select(DocumentChunk.content)
                .where(DocumentChunk.chapter_id == chapter.id)
                .order_by(DocumentChunk.material_id, DocumentChunk.chunk_index)
            )
        )
        n_slides = len(chapter.slides) or 6

        job.report(35, "Designing slides with AI")
        db.commit()
        deck = self._generate_deck(course.name, chapter.title, material, n_slides)
        chapter.replace_slides([self._to_slide(sd) for sd in deck])
        db.flush()

        self._warm_narration(chapter, course.voice_persona, job, db)

        chapter.complete_generation()
        job.complete()
        self.bus.publish([LectureGenerated(course.owner_id, course.id, chapter.id, chapter.label)], db)
        db.commit()

    def on_failure(self, job: Job, db: Session) -> None:
        chapter = db.get(Chapter, job.chapter_id)
        if chapter is not None:
            chapter.fail_generation()

    # ---------------- helpers ----------------
    def _generate_deck(self, course: str, chapter: str, material: str, n: int) -> list[dict]:
        last: Exception | None = None
        for _ in range(_MAX_DECK_ATTEMPTS):
            try:
                raw = self.llm.complete(
                    prompts.DECK_SYSTEM, prompts.deck_user(course, chapter, material, n),
                    max_tokens=4096, temperature=0.5,
                )
                return _parse_deck(raw)
            except (LLMUnavailable, ValueError) as e:  # JSONDecodeError is a ValueError
                last = e
        raise LLMUnavailable(str(last) if last else "deck generation failed")

    @staticmethod
    def _to_slide(sd: dict) -> Slide:
        html = str(sd.get("html", ""))
        bullets = sd.get("bullets")
        takeaways = sd.get("takeaways")
        return Slide(
            kicker=str(sd.get("kicker", "")).strip(),
            title=str(sd.get("title", "")).strip() or _title_from_html(html),
            bullets=[str(b) for b in bullets] if isinstance(bullets, list) else [],
            takeaways=[str(t) for t in takeaways] if isinstance(takeaways, list) else [],
            html=html,
            script=str(sd.get("script", "")),
        )

    def _warm_narration(self, chapter: Chapter, voice: str, job: Job, db: Session) -> None:
        """Pre-synthesize server TTS so the student's first request is a cache hit. Best effort."""
        if self.tts is None:
            return
        scripts = [s.script for s in chapter.ordered_slides if (s.script or "").strip()]
        if not scripts:
            return
        job.report(70, "Synthesizing narration")
        db.commit()
        for done, script in enumerate(scripts, start=1):
            try:
                self.tts.synthesize(script, voice=voice)
            except LLMUnavailable:
                break  # the live endpoint retries on demand
            job.report(70 + int(25 * done / len(scripts)), "Synthesizing narration")
            db.commit()


class JobProcessor:
    """Runs a job to completion; the entry point for every queue backend."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        handlers: list[JobHandler],
        settings: Settings,
    ) -> None:
        self.session_factory = session_factory
        self.handlers = {h.job_type: h for h in handlers}
        self.settings = settings
        self.queue: IJobQueue | None = None

    def bind_queue(self, queue: IJobQueue) -> None:
        self.queue = queue

    def dispatch(self, job_id: int) -> None:
        db = self.session_factory()
        try:
            job = db.get(Job, job_id)
            if job is None or job.is_done:
                return  # unknown or duplicate delivery
            handler = self.handlers.get(job.type)
            if handler is None:
                job.fail(f"Unknown job type: {job.type}")
                db.commit()
                return
            job.start()
            db.commit()
            try:
                handler.handle(job, db)
            except Exception as e:  # noqa: BLE001 - a background job must not die silently
                db.rollback()
                job = db.get(Job, job_id)
                self._retry_or_fail(job, handler, db, str(e) or type(e).__name__)
        finally:
            db.close()

    def _retry_or_fail(self, job: Job, handler: JobHandler, db: Session, message: str) -> None:
        if job.can_retry(self.settings.job_max_attempts) and self.queue is not None:
            job.schedule_retry(message)
            db.commit()
            self.queue.enqueue(job.id)
        else:
            job.fail(message)
            handler.on_failure(job, db)
            db.commit()

    def recover_pending(self) -> None:
        """Re-enqueue jobs stranded by a crash or restart (startup reconciliation)."""
        if self.queue is None:
            return
        db = self.session_factory()
        try:
            stranded = JobRepository(db).stranded()
            for job in stranded:
                job.requeue_after_restart()
            db.commit()
            ids = [j.id for j in stranded]
        finally:
            db.close()
        for job_id in ids:
            self.queue.enqueue(job_id)


def _title_from_html(html: str) -> str:
    """First heading of the slide markup, used when the model omits ``title``."""
    m = re.search(r"<h[1-6][^>]*>(.*?)</h[1-6]>", html, re.IGNORECASE | re.DOTALL)
    return re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else ""


def _parse_deck(text: str) -> list[dict]:
    """Tolerantly pull a JSON array of slide objects out of the model output."""
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("\n") + 1:] if "\n" in t else t
    start, end = t.find("["), t.rfind("]")
    if start != -1 and end > start:
        t = t[start:end + 1]
    data = json.loads(t)
    if not isinstance(data, list) or not data:
        raise ValueError("deck is not a non-empty JSON array")
    return [d for d in data if isinstance(d, dict)]
