"""Student-side records: enrollment, progress, AI chat log (UC17–UC19)."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.base import Base, utcnow

if TYPE_CHECKING:
    from app.domain.course import Course


class Enrollment(Base):
    """Association class Student —— Course (UC17)."""

    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_enroll"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    enrolled_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_accessed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_chapter_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    course: Mapped["Course"] = relationship(back_populates="enrollments")

    def touch(self, chapter_id: int, now: datetime | None = None) -> None:
        """Remember where the student is so "Continue" resumes there (UC18 step 2)."""
        self.last_chapter_id = chapter_id
        self.last_accessed_at = now or utcnow()


class StudentProgress(Base):
    """Association class Student —— Chapter holding learning telemetry (UC18)."""

    __tablename__ = "student_progress"
    __table_args__ = (UniqueConstraint("student_id", "chapter_id", name="uq_progress"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    completion_percentage: Mapped[float] = mapped_column(Float, default=0.0)
    time_spent_seconds: Mapped[int] = mapped_column(Integer, default=0)
    last_slide_index: Mapped[int] = mapped_column(Integer, default=0)
    slides_visited: Mapped[list] = mapped_column(JSON, default=list)
    # replay counts keyed by slide index (as a string), for the heatmap
    slide_replays: Mapped[dict] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    @classmethod
    def start(cls, student_id: int, chapter_id: int) -> "StudentProgress":
        # column defaults apply at INSERT, so set explicit values for the
        # in-memory object that ``sync`` reads before the flush
        return cls(
            student_id=student_id,
            chapter_id=chapter_id,
            completion_percentage=0.0,
            time_spent_seconds=0,
            last_slide_index=0,
            slides_visited=[],
            slide_replays={},
        )

    @property
    def is_complete(self) -> bool:
        return (self.completion_percentage or 0) >= 100

    def sync(
        self,
        last_slide_index: int,
        slides_visited: list[int],
        time_spent_seconds: int,
        completion_percentage: float,
        replayed_slide: int | None = None,
    ) -> None:
        """Merge a progress report from the player. Totals never decrease (BR16)."""
        self.last_slide_index = last_slide_index
        self.slides_visited = sorted(set(self.slides_visited or []) | set(slides_visited))
        self.time_spent_seconds = max(self.time_spent_seconds or 0, time_spent_seconds)
        self.completion_percentage = min(
            100.0, max(self.completion_percentage or 0.0, completion_percentage)
        )
        if replayed_slide is not None:
            replays = dict(self.slide_replays or {})
            key = str(replayed_slide)
            replays[key] = replays.get(key, 0) + 1
            self.slide_replays = replays


class AIChatLog(Base):
    """One question/answer exchange with the AI tutor (UC19, FR-75)."""

    __tablename__ = "ai_chat_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    slide_index: Mapped[int] = mapped_column(Integer, default=0)
    question: Mapped[str] = mapped_column(Text)
    response: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
