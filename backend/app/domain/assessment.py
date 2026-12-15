"""Assessment aggregate: Quiz → Question, QuizAttempt → QuizAnswer (UC14–UC16).

``Question`` is an abstract class with three concrete subclasses mapped by
single-table inheritance on ``quiz_questions.type``. Grading is polymorphic:
``QuizAttempt.record_answer`` calls ``question.grade(response)`` and never
branches on the question type. A multiple-choice question grades itself; an
essay or file question returns "needs manual grading" and the teacher scores it
later (UC16).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.errors import BusinessRuleViolation, InvalidStateTransition, NotFoundError
from app.domain.base import Base, EventSource, utcnow
from app.domain.enums import AttemptStatus, QuestionType
from app.domain.events import AttemptAwaitingReview, AttemptGraded

if TYPE_CHECKING:
    from app.domain.course import Chapter
    from app.domain.user import User

# BR10: allowed marks for a manually graded answer
MANUAL_MARKS = (0.0, 0.5, 1.0)


@dataclass(frozen=True)
class GradeResult:
    """Outcome of grading one answer. ``awarded is None`` means "teacher must grade"."""

    awarded: float | None

    @property
    def needs_review(self) -> bool:
        return self.awarded is None


class Quiz(Base):
    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    chapter: Mapped["Chapter"] = relationship(back_populates="quizzes")
    questions: Mapped[list["Question"]] = relationship(
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="Question.order_index",
    )
    attempts: Mapped[list["QuizAttempt"]] = relationship(
        back_populates="quiz", cascade="all, delete-orphan"
    )

    def add_question(self, question: "Question") -> None:
        question.validate(position=len(self.questions) + 1)
        question.order_index = len(self.questions)
        self.questions.append(question)

    def question(self, question_id: int) -> "Question":
        for q in self.questions:
            if q.id == question_id:
                return q
        raise NotFoundError("Question not found.")

    def submit(self, student: "User", responses: dict[int, Any]) -> "QuizAttempt":
        """UC15: create an attempt and grade every question polymorphically."""
        attempt = QuizAttempt(student_id=student.id, status=AttemptStatus.PENDING_REVIEW)
        self.attempts.append(attempt)
        for q in sorted(self.questions, key=lambda x: x.order_index):
            attempt.record_answer(q, responses.get(q.id))
        attempt.finalize_if_complete()
        if attempt.status == AttemptStatus.PENDING_REVIEW:
            attempt._record(
                AttemptAwaitingReview(
                    teacher_id=self.chapter.course.owner_id,
                    attempt=attempt,
                    student_name=student.name,
                    quiz_title=self.title,
                )
            )
        return attempt


class Question(Base):
    """Abstract question. Subclasses override :meth:`grade` and :meth:`validate`."""

    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id"))
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    type: Mapped[str] = mapped_column(String(8))
    text: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSON, default=list)
    correct_index: Mapped[int | None] = mapped_column(Integer, nullable=True)

    quiz: Mapped["Quiz"] = relationship(back_populates="questions")

    __mapper_args__ = {"polymorphic_on": "type", "polymorphic_abstract": True}

    # ---- Factory Method: build the right subclass from a type code ----
    @staticmethod
    def create(
        type_: str, text: str, options: list[str] | None = None, correct_index: int | None = None
    ) -> "Question":
        cls = _QUESTION_TYPES.get(type_)
        if cls is None:
            raise BusinessRuleViolation(f"Unknown question type: {type_}", code="bad_question")
        return cls(text=text.strip(), options=list(options or []), correct_index=correct_index)

    # ---- template methods ----
    @property
    def requires_manual_grading(self) -> bool:
        return True

    def validate(self, position: int) -> None:
        if not (self.text or "").strip():
            raise BusinessRuleViolation(f"Question {position} is missing text.", code="bad_question")

    def grade(self, response: Any) -> GradeResult:  # pragma: no cover - abstract
        raise NotImplementedError


class MultipleChoiceQuestion(Question):
    __mapper_args__ = {"polymorphic_identity": QuestionType.MULTIPLE_CHOICE.value}

    @property
    def requires_manual_grading(self) -> bool:
        return False

    def validate(self, position: int) -> None:
        super().validate(position)
        if len(self.options) < 2:
            raise BusinessRuleViolation(f"Question {position} needs at least 2 options.", code="bad_question")
        if self.correct_index is None or not 0 <= self.correct_index < len(self.options):
            raise BusinessRuleViolation(f"Question {position} needs a valid correct answer.", code="bad_question")

    def grade(self, response: Any) -> GradeResult:
        try:
            chosen = int(response) if response is not None else -1
        except (TypeError, ValueError):
            chosen = -1
        return GradeResult(1.0 if chosen == self.correct_index else 0.0)


class EssayQuestion(Question):
    __mapper_args__ = {"polymorphic_identity": QuestionType.ESSAY.value}

    def grade(self, response: Any) -> GradeResult:
        # an empty essay cannot earn marks, so it needs no review
        if response is None or not str(response).strip():
            return GradeResult(0.0)
        return GradeResult(None)


class FileUploadQuestion(Question):
    __mapper_args__ = {"polymorphic_identity": QuestionType.FILE_UPLOAD.value}

    def grade(self, response: Any) -> GradeResult:
        # response is the storage key of the uploaded file
        if not response:
            return GradeResult(0.0)
        return GradeResult(None)


_QUESTION_TYPES: dict[str, type[Question]] = {
    QuestionType.MULTIPLE_CHOICE.value: MultipleChoiceQuestion,
    QuestionType.ESSAY.value: EssayQuestion,
    QuestionType.FILE_UPLOAD.value: FileUploadQuestion,
}


class QuizAttempt(EventSource, Base):
    """One submission of a quiz. State machine: PENDING_REVIEW → GRADED (BR11)."""

    __tablename__ = "quiz_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id"))
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(16), default=AttemptStatus.PENDING_REVIEW)
    # percentage 0–100, NULL until every answer is graded (BR11)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    graded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    quiz: Mapped["Quiz"] = relationship(back_populates="attempts")
    student: Mapped["User"] = relationship()
    answers: Mapped[list["QuizAnswer"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )

    # ---------------- queries ----------------
    @property
    def is_graded(self) -> bool:
        return self.status == AttemptStatus.GRADED

    @property
    def pending_review(self) -> int:
        return sum(1 for a in self.answers if a.awarded is None)

    def answer_for(self, question_id: int) -> "QuizAnswer":
        for a in self.answers:
            # the FK is only set on flush; the relationship is always there
            qid = a.question.id if a.question is not None else a.question_id
            if qid == question_id:
                return a
        raise NotFoundError("Answer not found.")

    # ---------------- behaviour ----------------
    def record_answer(self, question: Question, response: Any) -> "QuizAnswer":
        result = question.grade(response)  # polymorphic dispatch
        answer = QuizAnswer(
            question=question,
            response=response,
            awarded=result.awarded,
            auto_graded=not result.needs_review,
        )
        self.answers.append(answer)
        return answer

    def grade_manually(self, question_id: int, awarded: float, feedback: str = "") -> None:
        """UC16 step 5: the teacher marks one pending answer (BR10)."""
        if self.is_graded:
            raise InvalidStateTransition("This attempt has already been graded.")
        if awarded not in MANUAL_MARKS:
            raise BusinessRuleViolation("Marks must be 0, 0.5 or 1.", code="bad_mark")
        answer = self.answer_for(question_id)
        if answer.auto_graded:
            raise BusinessRuleViolation("Multiple-choice answers are graded automatically.", code="auto_graded")
        answer.awarded = awarded
        answer.feedback = feedback.strip()

    def finalize_if_complete(self, now: datetime | None = None) -> bool:
        """PENDING_REVIEW → GRADED once no answer is pending; computes the score (BR11)."""
        if self.is_graded or self.pending_review:
            return False
        total = len(self.answers)
        earned = sum(a.awarded or 0.0 for a in self.answers)
        self.score = round(earned / total * 100, 1) if total else 0.0
        self.status = AttemptStatus.GRADED
        self.graded_at = now or utcnow()
        return True

    def complete_review(self) -> None:
        """UC16 step 7: close grading; fails if an answer is still ungraded (alt 6a)."""
        if not self.finalize_if_complete():
            if self.is_graded:
                raise InvalidStateTransition("This attempt has already been graded.")
            raise InvalidStateTransition("Some answers have not been graded yet.", code="incomplete_review")
        chapter = self.quiz.chapter
        self._record(
            AttemptGraded(
                student_id=self.student_id,
                attempt_id=self.id,
                chapter_id=chapter.id,
                quiz_title=self.quiz.title,
                score=self.score or 0.0,
            )
        )


class QuizAnswer(Base):
    """The response to one question inside an attempt (composition)."""

    __tablename__ = "quiz_answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("quiz_attempts.id"))
    question_id: Mapped[int] = mapped_column(ForeignKey("quiz_questions.id"))
    # option index (mc), text (essay) or storage key (file)
    response: Mapped[Any] = mapped_column(JSON, nullable=True)
    awarded: Mapped[float | None] = mapped_column(Float, nullable=True)  # NULL = awaiting review
    auto_graded: Mapped[bool] = mapped_column(default=False)
    feedback: Mapped[str] = mapped_column(Text, default="")

    attempt: Mapped["QuizAttempt"] = relationship(back_populates="answers")
    question: Mapped["Question"] = relationship()
