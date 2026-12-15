"""Course aggregate: Course → Chapter → Slide (UC06–UC09, UC11–UC13).

The two state machines of the authoring workflow live here:

* ``Course.status``      DRAFT ⇄ PUBLISHED            (BR04, BR05, BR06)
* ``Chapter.script_status`` PENDING → PROCESSING → APPROVED, APPROVED → PENDING on edit (BR08)
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.errors import ConflictError, InvalidStateTransition, NotFoundError
from app.domain.base import Base, EventSource, utcnow
from app.domain.enums import CourseStatus, ScriptStatus
from app.domain.events import CourseRevertedToDraft

if TYPE_CHECKING:
    from app.domain.assessment import Quiz
    from app.domain.learning import Enrollment
    from app.domain.material import DocumentChunk, Material
    from app.domain.user import User


class CourseNotReady(ConflictError):
    """BR04 failed; ``problems`` lists every chapter that blocks publishing."""

    default_code = "incomplete"


class Course(EventSource, Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(200))
    join_code: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(16), default=CourseStatus.DRAFT)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # virtual lecturer configuration, shared by every chapter (UC08)
    avatar_name: Mapped[str] = mapped_column(String(60), default="Lumen")
    voice_persona: Mapped[str] = mapped_column(String(40), default="troy")

    owner: Mapped["User"] = relationship(back_populates="courses")
    chapters: Mapped[list["Chapter"]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="Chapter.order_index",
    )
    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )

    # ---------------- queries ----------------
    @property
    def is_published(self) -> bool:
        return self.status == CourseStatus.PUBLISHED

    @property
    def ordered_chapters(self) -> list["Chapter"]:
        return sorted(self.chapters, key=lambda c: c.order_index)

    def is_owned_by(self, user_id: int) -> bool:
        return self.owner_id == user_id

    def chapter(self, chapter_id: int) -> "Chapter":
        for ch in self.chapters:
            if ch.id == chapter_id:
                return ch
        raise NotFoundError("Chapter not found.")

    def is_enrolled(self, student_id: int) -> bool:
        return any(e.student_id == student_id for e in self.enrollments)

    # ---------------- state machine ----------------
    def publish(self) -> None:
        """DRAFT → PUBLISHED, only when every chapter is approved (BR04)."""
        if self.is_published:
            raise InvalidStateTransition("Course is already published.")
        problems = [
            f"{ch.label}: script not approved"
            for ch in self.ordered_chapters
            if not ch.is_ready
        ]
        if not self.chapters:
            problems.append("The course has no chapters.")
        if problems:
            raise CourseNotReady("Some chapters are not ready to publish.", problems=problems)
        self.status = CourseStatus.PUBLISHED

    def on_content_changed(self) -> None:
        """PUBLISHED → DRAFT when a chapter stops being approved (BR05)."""
        if self.is_published:
            self.status = CourseStatus.DRAFT
            self._record(CourseRevertedToDraft(self.owner_id, self.id, self.name))

    # ---------------- behaviour ----------------
    def rename(self, name: str) -> None:
        if self.is_published:  # BR06
            raise InvalidStateTransition(
                "Course name can only be changed while in draft.", code="locked"
            )
        self.name = name.strip()

    def configure_avatar(self, avatar_name: str, voice_persona: str) -> None:
        self.avatar_name = avatar_name
        self.voice_persona = voice_persona

    def add_chapter(self, title: str = "") -> "Chapter":
        next_idx = max((c.order_index for c in self.chapters), default=0) + 1
        chapter = Chapter(title=title.strip(), order_index=next_idx, script_status=ScriptStatus.PENDING)
        self.chapters.append(chapter)
        self.on_content_changed()  # a new, unapproved chapter (BR05)
        return chapter

    def move_chapter(self, chapter: "Chapter", direction: int) -> None:
        """Swap a chapter with its neighbour; ``direction`` is -1 (up) or +1 (down)."""
        ordered = self.ordered_chapters
        i = ordered.index(chapter)
        j = i + direction
        if direction not in (-1, 1) or not 0 <= j < len(ordered):
            raise ConflictError("The chapter cannot be moved further.", code="cannot_move")
        other = ordered[j]
        chapter.order_index, other.order_index = other.order_index, chapter.order_index

    def remove_chapter(self, chapter: "Chapter") -> None:
        self.chapters.remove(chapter)


class Chapter(Base):
    __tablename__ = "chapters"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    title: Mapped[str] = mapped_column(String(200), default="")
    order_index: Mapped[int] = mapped_column(Integer, default=1)
    script_status: Mapped[str] = mapped_column(String(16), default=ScriptStatus.PENDING)

    course: Mapped["Course"] = relationship(back_populates="chapters")
    slides: Mapped[list["Slide"]] = relationship(
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="Slide.order_index",
    )
    materials: Mapped[list["Material"]] = relationship(
        back_populates="chapter", cascade="all, delete-orphan"
    )
    quizzes: Mapped[list["Quiz"]] = relationship(
        back_populates="chapter", cascade="all, delete-orphan"
    )
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="chapter", cascade="all, delete-orphan"
    )

    # ---------------- queries ----------------
    @property
    def label(self) -> str:
        return self.title or f"Chapter {self.order_index}"

    @property
    def is_ready(self) -> bool:
        return self.script_status == ScriptStatus.APPROVED

    @property
    def ordered_slides(self) -> list["Slide"]:
        return sorted(self.slides, key=lambda s: s.order_index)

    @property
    def quiz(self) -> "Quiz | None":
        return self.quizzes[0] if self.quizzes else None

    def slide(self, slide_id: int) -> "Slide":
        for s in self.slides:
            if s.id == slide_id:
                return s
        raise NotFoundError("Slide not found.")

    # ---------------- state machine ----------------
    def start_generation(self) -> None:
        """PENDING/APPROVED → PROCESSING (UC11)."""
        if self.script_status == ScriptStatus.PROCESSING:
            raise InvalidStateTransition("The lecture is already being generated.", code="busy")
        was_ready = self.is_ready
        self.script_status = ScriptStatus.PROCESSING
        if was_ready and self.course is not None:
            self.course.on_content_changed()

    def complete_generation(self) -> None:
        """PROCESSING → APPROVED: the generated lecture is ready (UC11 step 7)."""
        self.script_status = ScriptStatus.APPROVED

    def fail_generation(self) -> None:
        """PROCESSING → PENDING when generation gives up (UC11 alt 5a)."""
        if self.script_status == ScriptStatus.PROCESSING:
            self.script_status = ScriptStatus.PENDING

    def approve(self) -> None:
        """PENDING → APPROVED after the teacher reviews the slides (UC13)."""
        if self.script_status == ScriptStatus.PROCESSING:
            raise InvalidStateTransition("The lecture is still being generated. Please wait.", code="busy")
        if not self.slides or any(not (s.script or "").strip() for s in self.slides):
            raise InvalidStateTransition(
                "Every slide needs a narration script before the chapter can be approved.",
                code="incomplete",
            )
        self.script_status = ScriptStatus.APPROVED

    def mark_edited(self) -> None:
        """APPROVED → PENDING when its content changes (BR08), cascading BR05."""
        if self.script_status == ScriptStatus.APPROVED:
            self.script_status = ScriptStatus.PENDING
            if self.course is not None:
                self.course.on_content_changed()

    # ---------------- behaviour ----------------
    def rename(self, title: str) -> None:
        self.title = title.strip()

    def add_slide(self, **fields) -> "Slide":
        next_idx = max((s.order_index for s in self.slides), default=-1) + 1
        fields.setdefault("kicker", self.title or "Chapter")
        slide = Slide(order_index=next_idx, **fields)
        self.slides.append(slide)
        self.mark_edited()
        return slide

    def remove_slide(self, slide: "Slide") -> None:
        self.slides.remove(slide)
        self.mark_edited()

    def replace_slides(self, slides: list["Slide"]) -> None:
        """Swap in a freshly generated deck (idempotent across job retries)."""
        self.slides.clear()
        for i, s in enumerate(slides):
            s.order_index = i
            self.slides.append(s)


class Slide(Base):
    __tablename__ = "slides"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    kicker: Mapped[str] = mapped_column(String(160), default="")
    title: Mapped[str] = mapped_column(String(200), default="")
    bullets: Mapped[list] = mapped_column(JSON, default=list)
    html: Mapped[str] = mapped_column(Text, default="")
    script: Mapped[str] = mapped_column(Text, default="")
    takeaways: Mapped[list] = mapped_column(JSON, default=list)

    chapter: Mapped["Chapter"] = relationship(back_populates="slides")

    def edit_script(self, script: str) -> None:
        self.script = script
        self.chapter.mark_edited()

    def edit_title(self, title: str) -> None:
        self.title = title
        self.chapter.mark_edited()

    def edit_html(self, html: str) -> None:
        self.html = html
        self.chapter.mark_edited()
