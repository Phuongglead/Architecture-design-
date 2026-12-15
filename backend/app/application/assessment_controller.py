"""P4 Kiểm tra – đánh giá — UC14 Soạn bài kiểm tra, UC15 Làm bài kiểm tra, UC16 Chấm bài tự luận."""
from __future__ import annotations

import os

from sqlalchemy.orm import Session

from app.application.dto import (
    AnswerReviewOut,
    AttemptReviewOut,
    GradeItemIn,
    PendingAttemptOut,
    QuizFullOut,
    QuizOut,
    QuizQuestionIn,
    QuizResultOut,
    UploadedAnswerOut,
)
from app.application.events import EventBus
from app.core.config import Settings
from app.core.errors import BusinessRuleViolation, ForbiddenError, NotFoundError, PayloadTooLargeError
from app.domain import Course, Question, QuestionType, Quiz, QuizAttempt, User
from app.infrastructure.persistence.repositories import AttemptRepository, ChapterRepository, QuizRepository
from app.infrastructure.storage.file_storage import IFileStorage


def _file_name(key: str | None) -> str | None:
    """Original file name from a key like ``answers/q3/1a2b3c4d_report.pdf``."""
    if not key:
        return None
    base = os.path.basename(str(key))
    return base.split("_", 1)[1] if "_" in base else base


class AssessmentController:
    def __init__(self, db: Session, storage: IFileStorage, bus: EventBus, settings: Settings) -> None:
        self.db = db
        self.storage = storage
        self.bus = bus
        self.settings = settings
        self.chapters = ChapterRepository(db)
        self.quizzes = QuizRepository(db)
        self.attempts = AttemptRepository(db)

    # ---------------- access rules ----------------
    @staticmethod
    def _require_enrolled(course: Course, student: User) -> None:
        """BR18: only enrolled students of a published course."""
        if not course.is_published or not course.is_enrolled(student.id):
            raise ForbiddenError("You are not enrolled in this course.", code="not_enrolled")

    def _quiz_for_student(self, student: User, quiz_id: int) -> Quiz:
        quiz = self.quizzes.get_or_raise(quiz_id)
        self._require_enrolled(quiz.chapter.course, student)
        return quiz

    def _attempt_for(self, user: User, attempt_id: int) -> QuizAttempt:
        """The owning student or the course's teacher may see an attempt."""
        attempt = self.attempts.get(attempt_id)
        if attempt is None:
            raise NotFoundError("Attempt not found.")
        course = attempt.quiz.chapter.course
        if attempt.student_id != user.id and not course.is_owned_by(user.id):
            raise NotFoundError("Attempt not found.")
        return attempt

    # ---------------- UC14 ----------------
    def create_quiz(self, teacher: User, chapter_id: int, title: str, questions: list[QuizQuestionIn]) -> QuizOut:
        chapter = self.chapters.get_owned(chapter_id, teacher.id)
        quiz = Quiz(title=title.strip())
        for q in questions:  # Factory Method picks the subclass; add_question validates (BR09)
            quiz.add_question(Question.create(q.type, q.text, q.options, q.correct_index))
        chapter.quizzes.append(quiz)
        self.db.commit()
        self.db.refresh(quiz)
        return QuizOut.model_validate(quiz)

    def delete_quiz(self, teacher: User, quiz_id: int) -> None:
        quiz = self.quizzes.get_or_raise(quiz_id)
        self.chapters.get_owned(quiz.chapter_id, teacher.id)
        self.quizzes.delete(quiz)
        self.db.commit()

    def quiz_for_teacher(self, teacher: User, chapter_id: int) -> QuizFullOut | None:
        self.chapters.get_owned(chapter_id, teacher.id)
        quiz = self.quizzes.first_for_chapter(chapter_id)
        return QuizFullOut.model_validate(quiz) if quiz else None

    def quiz_for_chapter(self, user: User, chapter_id: int) -> QuizOut | None:
        """Student-safe view: no answer key."""
        chapter = self.chapters.get_or_raise(chapter_id)
        if not chapter.course.is_owned_by(user.id):
            self._require_enrolled(chapter.course, user)
        quiz = self.quizzes.first_for_chapter(chapter_id)
        return QuizOut.model_validate(quiz) if quiz else None

    # ---------------- UC15 ----------------
    def upload_answer_file(self, student: User, quiz_id: int, question_id: int,
                           filename: str, data: bytes) -> UploadedAnswerOut:
        quiz = self._quiz_for_student(student, quiz_id)
        if quiz.question(question_id).type != QuestionType.FILE_UPLOAD:
            raise BusinessRuleViolation("This question does not take a file.", code="not_file_question")
        if len(data) > self.settings.max_upload_mb * 1024 * 1024:
            raise PayloadTooLargeError(
                f"File is too large. Maximum allowed size is {self.settings.max_upload_mb} MB."
            )
        key = self.storage.write(IFileStorage.new_key(f"answers/s{student.id}/q{question_id}", filename), data)
        return UploadedAnswerOut(key=key, file_name=filename)

    def submit(self, student: User, quiz_id: int, answers: dict[str, object]) -> QuizResultOut:
        quiz = self._quiz_for_student(student, quiz_id)
        responses: dict[int, object] = {}
        for k, v in answers.items():
            try:
                responses[int(k)] = v
            except (TypeError, ValueError):
                continue
        for q in quiz.questions:  # a file answer must be a key this student uploaded
            key = responses.get(q.id)
            if q.type == QuestionType.FILE_UPLOAD and key and not str(key).startswith(f"answers/s{student.id}/"):
                raise BusinessRuleViolation("Invalid file answer.", code="bad_file_answer")
        attempt = quiz.submit(student, responses)  # grades every question polymorphically
        self.db.flush()
        self.bus.publish_from(self.db, attempt)  # → teacher notified if review is needed
        self.db.commit()
        self.db.refresh(attempt)
        return self._result(attempt)

    def latest_attempt(self, student: User, chapter_id: int) -> QuizResultOut | None:
        quiz = self.quizzes.first_for_chapter(chapter_id)
        if quiz is None:
            return None
        attempt = self.attempts.latest_for(student.id, quiz.id)
        return self._result(attempt) if attempt else None

    @staticmethod
    def _result(attempt: QuizAttempt) -> QuizResultOut:
        per_question: list[dict] = []
        auto_total = correct = 0
        for a in sorted(attempt.answers, key=lambda x: x.question.order_index):
            q = a.question
            item: dict = {"id": q.id, "type": q.type, "feedback": a.feedback or ""}
            if a.auto_graded and q.type == QuestionType.MULTIPLE_CHOICE:
                auto_total += 1
                correct += int(a.awarded == 1.0)
                item.update(correct=a.awarded == 1.0, chosen=a.response, correct_index=q.correct_index)
            else:
                item.update(pending=a.awarded is None, awarded=a.awarded,
                            answer=_file_name(a.response) if q.type == QuestionType.FILE_UPLOAD else a.response)
            per_question.append(item)
        return QuizResultOut(
            attempt_id=attempt.id, status=attempt.status, score=attempt.score, total=auto_total,
            correct=correct, pending_review=attempt.pending_review, per_question=per_question,
        )

    # ---------------- UC16 ----------------
    def pending_attempts(self, teacher: User) -> list[PendingAttemptOut]:
        out = []
        for a in self.attempts.pending_for_teacher(teacher.id):
            chapter = a.quiz.chapter
            out.append(PendingAttemptOut(
                attempt_id=a.id, student_name=a.student.name, course_name=chapter.course.name,
                chapter_title=chapter.label, quiz_title=a.quiz.title, submitted_at=a.created_at,
                pending=a.pending_review,
            ))
        return out

    def attempt_review(self, user: User, attempt_id: int) -> AttemptReviewOut:
        attempt = self._attempt_for(user, attempt_id)
        answers = []
        for a in sorted(attempt.answers, key=lambda x: x.question.order_index):
            q = a.question
            answers.append(AnswerReviewOut(
                question_id=q.id, type=q.type, text=q.text, options=list(q.options or []),
                correct_index=q.correct_index, response=a.response,
                file_name=_file_name(a.response) if q.type == QuestionType.FILE_UPLOAD else None,
                awarded=a.awarded, auto_graded=a.auto_graded, feedback=a.feedback or "",
            ))
        return AttemptReviewOut(
            attempt_id=attempt.id, status=attempt.status, score=attempt.score,
            student_name=attempt.student.name, quiz_title=attempt.quiz.title,
            chapter_id=attempt.quiz.chapter_id, submitted_at=attempt.created_at, answers=answers,
        )

    def grade(self, teacher: User, attempt_id: int, grades: list[GradeItemIn]) -> AttemptReviewOut:
        attempt = self._attempt_for(teacher, attempt_id)
        if not attempt.quiz.chapter.course.is_owned_by(teacher.id):
            raise NotFoundError("Attempt not found.")
        for g in grades:
            attempt.grade_manually(g.question_id, g.awarded, g.feedback)  # BR10
        attempt.complete_review()  # BR11 → GRADED, raises if something is still ungraded
        self.bus.publish_from(self.db, attempt)  # → student notified
        self.db.commit()
        return self.attempt_review(teacher, attempt_id)

    def answer_file(self, user: User, attempt_id: int, question_id: int) -> tuple[str, bytes]:
        attempt = self._attempt_for(user, attempt_id)
        key = attempt.answer_for(question_id).response
        if not key or attempt.answer_for(question_id).question.type != QuestionType.FILE_UPLOAD:
            raise NotFoundError("No file for this answer.")
        return _file_name(key) or "answer", self.storage.read(str(key))
