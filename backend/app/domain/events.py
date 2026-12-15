"""Domain events raised by aggregates and delivered by the application event bus."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.domain.assessment import QuizAttempt


@dataclass(frozen=True)
class LectureGenerated:
    """UC11: the AI finished generating a chapter's lecture."""

    teacher_id: int
    course_id: int
    chapter_id: int
    chapter_title: str


@dataclass(frozen=True)
class CourseRevertedToDraft:
    """BR05: a published course went back to draft because content changed."""

    teacher_id: int
    course_id: int
    course_name: str


@dataclass(frozen=True)
class AttemptAwaitingReview:
    """UC15 → UC16: a submission has answers the teacher must grade."""

    teacher_id: int
    attempt: "QuizAttempt"  # its id is assigned on flush, read by the handler
    student_name: str
    quiz_title: str


@dataclass(frozen=True)
class AttemptGraded:
    """UC16: the teacher finished grading; the student can see the score."""

    student_id: int
    attempt_id: int
    chapter_id: int
    quiz_title: str
    score: float
