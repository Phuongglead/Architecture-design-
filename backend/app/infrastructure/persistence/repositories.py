"""Persistence mechanism: one repository per aggregate (Repository/DAO pattern).

Controllers load and store entities only through these classes, so the SQL
lives in one layer and the use-case code reads as domain operations. Each
repository works inside the caller's ``Session`` (the unit of work); the
controller decides when to commit.
"""
from __future__ import annotations

from datetime import datetime
from typing import Generic, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.domain import (
    AIChatLog,
    AttemptStatus,
    Chapter,
    Course,
    Enrollment,
    Job,
    JobStatus,
    Material,
    Notification,
    Quiz,
    QuizAttempt,
    StudentProgress,
    User,
)

T = TypeVar("T")


class Repository(Generic[T]):
    model: type[T]
    not_found_message = "Not found."

    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, entity_id: int) -> T | None:
        return self.db.get(self.model, entity_id)

    def get_or_raise(self, entity_id: int) -> T:
        entity = self.get(entity_id)
        if entity is None:
            raise NotFoundError(self.not_found_message)
        return entity

    def add(self, entity: T) -> T:
        self.db.add(entity)
        return entity

    def delete(self, entity: T) -> None:
        self.db.delete(entity)


class UserRepository(Repository[User]):
    model = User
    not_found_message = "User not found."

    def find_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower()))

    def find_by_reset_token(self, token_hash: str) -> User | None:
        return self.db.scalar(select(User).where(User.reset_token_hash == token_hash))


class CourseRepository(Repository[Course]):
    model = Course
    not_found_message = "Course not found."

    def list_by_owner(self, owner_id: int) -> list[Course]:
        return list(
            self.db.scalars(select(Course).where(Course.owner_id == owner_id).order_by(Course.created_at.desc()))
        )

    def get_owned(self, course_id: int, owner_id: int) -> Course:
        """BR19: a teacher only sees their own courses; anything else is "not found"."""
        course = self.get(course_id)
        if course is None or not course.is_owned_by(owner_id):
            raise NotFoundError(self.not_found_message)
        return course

    def find_by_join_code(self, code: str) -> Course | None:
        return self.db.scalar(select(Course).where(Course.join_code == code.strip().upper()))

    def join_code_exists(self, code: str) -> bool:
        return self.db.scalar(select(Course.id).where(Course.join_code == code)) is not None


class ChapterRepository(Repository[Chapter]):
    model = Chapter
    not_found_message = "Chapter not found."

    def get_owned(self, chapter_id: int, owner_id: int) -> Chapter:
        chapter = self.get(chapter_id)
        if chapter is None or not chapter.course.is_owned_by(owner_id):
            raise NotFoundError(self.not_found_message)
        return chapter


class MaterialRepository(Repository[Material]):
    model = Material
    not_found_message = "Material not found."

    def unindexed_for_chapter(self, chapter_id: int) -> list[Material]:
        return [m for m in self.db.scalars(select(Material).where(Material.chapter_id == chapter_id))
                if not m.is_indexed]


class QuizRepository(Repository[Quiz]):
    model = Quiz
    not_found_message = "Quiz not found."

    def first_for_chapter(self, chapter_id: int) -> Quiz | None:
        return self.db.scalar(select(Quiz).where(Quiz.chapter_id == chapter_id).order_by(Quiz.id).limit(1))


class AttemptRepository(Repository[QuizAttempt]):
    model = QuizAttempt
    not_found_message = "Attempt not found."

    def pending_for_teacher(self, teacher_id: int) -> list[QuizAttempt]:
        stmt = (
            select(QuizAttempt)
            .join(Quiz, QuizAttempt.quiz_id == Quiz.id)
            .join(Chapter, Quiz.chapter_id == Chapter.id)
            .join(Course, Chapter.course_id == Course.id)
            .where(Course.owner_id == teacher_id, QuizAttempt.status == AttemptStatus.PENDING_REVIEW)
            .order_by(QuizAttempt.created_at)
        )
        return list(self.db.scalars(stmt))

    def latest_for(self, student_id: int, quiz_id: int) -> QuizAttempt | None:
        return self.db.scalar(
            select(QuizAttempt)
            .where(QuizAttempt.student_id == student_id, QuizAttempt.quiz_id == quiz_id)
            .order_by(QuizAttempt.created_at.desc(), QuizAttempt.id.desc())
            .limit(1)
        )


class EnrollmentRepository(Repository[Enrollment]):
    model = Enrollment

    def find(self, student_id: int, course_id: int) -> Enrollment | None:
        return self.db.scalar(
            select(Enrollment).where(Enrollment.student_id == student_id, Enrollment.course_id == course_id)
        )

    def list_for_student(self, student_id: int) -> list[Enrollment]:
        return list(
            self.db.scalars(
                select(Enrollment)
                .where(Enrollment.student_id == student_id)
                .order_by(Enrollment.last_accessed_at.desc())
            )
        )


class ProgressRepository(Repository[StudentProgress]):
    model = StudentProgress

    def find(self, student_id: int, chapter_id: int) -> StudentProgress | None:
        return self.db.scalar(
            select(StudentProgress).where(
                StudentProgress.student_id == student_id, StudentProgress.chapter_id == chapter_id
            )
        )


class ChatLogRepository(Repository[AIChatLog]):
    model = AIChatLog

    def count_since(self, student_id: int, since: datetime) -> int:
        return self.db.scalar(
            select(func.count(AIChatLog.id)).where(
                AIChatLog.student_id == student_id, AIChatLog.created_at >= since
            )
        ) or 0


class NotificationRepository(Repository[Notification]):
    model = Notification
    not_found_message = "Notification not found."

    def recent_for(self, user_id: int, limit: int = 20) -> list[Notification]:
        return list(
            self.db.scalars(
                select(Notification)
                .where(Notification.user_id == user_id)
                .order_by(Notification.created_at.desc(), Notification.id.desc())
                .limit(limit)
            )
        )

    def unread_for(self, user_id: int) -> list[Notification]:
        return list(
            self.db.scalars(select(Notification).where(Notification.user_id == user_id, Notification.read.is_(False)))
        )


class JobRepository(Repository[Job]):
    model = Job

    def latest_for_chapter(self, chapter_id: int) -> Job | None:
        return self.db.scalar(select(Job).where(Job.chapter_id == chapter_id).order_by(Job.id.desc()).limit(1))

    def stranded(self) -> list[Job]:
        return list(self.db.scalars(select(Job).where(Job.status.in_([JobStatus.QUEUED, JobStatus.PROCESSING]))))

    def queued_ids(self) -> list[int]:
        return list(self.db.scalars(select(Job.id).where(Job.status == JobStatus.QUEUED)))
