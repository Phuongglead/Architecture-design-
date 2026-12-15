"""Background job (UC10 indexing, UC11 generation).

State machine: QUEUED → PROCESSING → DONE | FAILED, with PROCESSING → QUEUED on a
retry or after a crash (NFR-REL-01, BR17). The ``jobs`` table is the durable
source of truth; the queue only carries "job N is ready" hints.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.base import Base, utcnow
from app.domain.enums import JobStatus, JobType


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    type: Mapped[str] = mapped_column(String(40), default=JobType.SCRIPT_GENERATION)
    status: Mapped[str] = mapped_column(String(16), default=JobStatus.QUEUED)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage_label: Mapped[str] = mapped_column(String(80), default="Queued")
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    @classmethod
    def queue(cls, chapter_id: int, job_type: JobType) -> "Job":
        return cls(
            chapter_id=chapter_id,
            type=job_type,
            status=JobStatus.QUEUED,
            progress=0,
            stage_label="Queued",
            attempts=0,
        )

    @property
    def is_done(self) -> bool:
        return self.status == JobStatus.DONE

    @property
    def is_active(self) -> bool:
        return self.status in (JobStatus.QUEUED, JobStatus.PROCESSING)

    def start(self) -> None:
        self.status = JobStatus.PROCESSING
        self.attempts = (self.attempts or 0) + 1
        self.error = None

    def report(self, progress: int, stage_label: str) -> None:
        self.progress = progress
        self.stage_label = stage_label

    def complete(self) -> None:
        self.status = JobStatus.DONE
        self.progress = 100
        self.stage_label = "Complete"

    def can_retry(self, max_attempts: int) -> bool:
        return (self.attempts or 0) < max_attempts

    def schedule_retry(self, error: str) -> None:
        self.status = JobStatus.QUEUED
        self.stage_label = "Retrying"
        self.error = error[:480]

    def fail(self, error: str) -> None:
        self.status = JobStatus.FAILED
        self.stage_label = "Failed"
        self.error = error[:480]

    def requeue_after_restart(self) -> None:
        if self.status == JobStatus.PROCESSING:
            self.status = JobStatus.QUEUED
            self.stage_label = "Re-queued after restart"
