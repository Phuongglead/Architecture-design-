"""Read model for dashboards and analytics (UC20–UC22).

Aggregate queries that span several aggregates live here rather than in the
entities: they only read, and doing them in SQL avoids loading whole graphs.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain import (
    AIChatLog,
    Chapter,
    Course,
    Engagement,
    Enrollment,
    Quiz,
    QuizAttempt,
    Slide,
    StudentProgress,
    User,
    utcnow,
)

# BR15: inactive for longer than this → "missed"
MISSED_DAYS = 7


class AnalyticsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ---------------- helpers ----------------
    def _chapter_ids(self, course_id: int) -> list[int]:
        return list(self.db.scalars(select(Chapter.id).where(Chapter.course_id == course_id)))

    def _quiz_ids(self, chapter_ids: list[int]) -> list[int]:
        if not chapter_ids:
            return []
        return list(self.db.scalars(select(Quiz.id).where(Quiz.chapter_id.in_(chapter_ids))))

    # ---------------- per course ----------------
    def enrolled_count(self, course_id: int) -> int:
        return self.db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == course_id)) or 0

    def ai_question_count(self, course_id: int, student_id: int | None = None) -> int:
        chapter_ids = self._chapter_ids(course_id)
        if not chapter_ids:
            return 0
        stmt = select(func.count(AIChatLog.id)).where(AIChatLog.chapter_id.in_(chapter_ids))
        if student_id is not None:
            stmt = stmt.where(AIChatLog.student_id == student_id)
        return self.db.scalar(stmt) or 0

    def average_score(self, course_id: int, student_id: int | None = None) -> float:
        """Mean of graded attempts; attempts awaiting review have NULL score and are skipped."""
        quiz_ids = self._quiz_ids(self._chapter_ids(course_id))
        if not quiz_ids:
            return 0.0
        stmt = select(func.avg(QuizAttempt.score)).where(QuizAttempt.quiz_id.in_(quiz_ids))
        if student_id is not None:
            stmt = stmt.where(QuizAttempt.student_id == student_id)
        avg = self.db.scalar(stmt)
        return round(float(avg), 1) if avg is not None else 0.0

    def chapter_stats(self, chapter: Chapter) -> tuple[int, bool]:
        """``(slide_count, has_quiz)`` for a chapter card."""
        slides = self.db.scalar(select(func.count(Slide.id)).where(Slide.chapter_id == chapter.id)) or 0
        has_quiz = self.db.scalar(select(Quiz.id).where(Quiz.chapter_id == chapter.id).limit(1)) is not None
        return slides, has_quiz

    # ---------------- per student ----------------
    def completion(self, student_id: int, course_id: int) -> float:
        """Average completion across all chapters; unstarted chapters count as 0."""
        chapter_ids = self._chapter_ids(course_id)
        if not chapter_ids:
            return 0.0
        rows = list(
            self.db.scalars(
                select(StudentProgress.completion_percentage).where(
                    StudentProgress.student_id == student_id,
                    StudentProgress.chapter_id.in_(chapter_ids),
                )
            )
        )
        return round(sum(rows) / len(chapter_ids), 1) if rows else 0.0

    def time_spent_seconds(self, student_id: int, course_id: int) -> int:
        chapter_ids = self._chapter_ids(course_id)
        if not chapter_ids:
            return 0
        return self.db.scalar(
            select(func.coalesce(func.sum(StudentProgress.time_spent_seconds), 0)).where(
                StudentProgress.student_id == student_id,
                StudentProgress.chapter_id.in_(chapter_ids),
            )
        ) or 0

    def completed_chapters(self, student_id: int, course_id: int) -> int:
        chapter_ids = self._chapter_ids(course_id)
        if not chapter_ids:
            return 0
        return self.db.scalar(
            select(func.count(StudentProgress.id)).where(
                StudentProgress.student_id == student_id,
                StudentProgress.chapter_id.in_(chapter_ids),
                StudentProgress.completion_percentage >= 100,
            )
        ) or 0

    def engagement(self, student_id: int, course_id: int, completion: float) -> Engagement:
        """BR15."""
        if completion >= 100:
            return Engagement.FINISHED
        enr = self.db.scalar(
            select(Enrollment).where(Enrollment.student_id == student_id, Enrollment.course_id == course_id)
        )
        if enr and enr.last_accessed_at:
            last = enr.last_accessed_at.replace(tzinfo=None)
            if last < utcnow().replace(tzinfo=None) - timedelta(days=MISSED_DAYS):
                return Engagement.MISSED
        return Engagement.ACTIVE

    def student_rows(self, course_id: int) -> list[dict]:
        rows: list[dict] = []
        for enr in self.db.scalars(select(Enrollment).where(Enrollment.course_id == course_id)):
            user = self.db.get(User, enr.student_id)
            if not user:
                continue
            completion = self.completion(user.id, course_id)
            rows.append({
                "name": user.name,
                "state": self.engagement(user.id, course_id, completion).value,
                "score": self.average_score(course_id, user.id),
                "questions": self.ai_question_count(course_id, user.id),
                "completion": completion,
            })
        return rows

    def quiz_history(self, student_id: int, courses: list[Course]) -> list[dict]:
        history: list[dict] = []
        for course in courses:
            for ch in course.ordered_chapters:
                for quiz in ch.quizzes:
                    attempt = self.db.scalar(
                        select(QuizAttempt)
                        .where(QuizAttempt.quiz_id == quiz.id, QuizAttempt.student_id == student_id)
                        .order_by(QuizAttempt.created_at.desc(), QuizAttempt.id.desc())
                        .limit(1)
                    )
                    if attempt is None:
                        state = "missed"
                    else:
                        state = "done" if attempt.is_graded else "pending"
                    history.append({
                        "course": course.name,
                        "chapter": ch.label,
                        "chapter_id": ch.id,
                        "quiz": quiz.title,
                        "score": attempt.score if attempt else None,
                        "date": attempt.created_at.strftime("%b %d") if attempt else "—",
                        "state": state,
                    })
        return history

    # ---------------- per chapter ----------------
    def heatmap(self, chapter: Chapter) -> dict:
        """Replay and AI-question counts per slide (UC21 step 4)."""
        slides = chapter.ordered_slides
        n = len(slides)
        replay, question = [0] * n, [0] * n
        for prog in self.db.scalars(select(StudentProgress).where(StudentProgress.chapter_id == chapter.id)):
            for k, v in (prog.slide_replays or {}).items():
                try:
                    idx = int(k)
                except (TypeError, ValueError):
                    continue
                if 0 <= idx < n:
                    replay[idx] += int(v)
        for idx in self.db.scalars(select(AIChatLog.slide_index).where(AIChatLog.chapter_id == chapter.id)):
            if 0 <= idx < n:
                question[idx] += 1
        return {"slides": [s.title for s in slides], "replay": replay, "question": question}
