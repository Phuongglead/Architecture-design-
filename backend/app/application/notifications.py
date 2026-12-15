"""Notifications: the event subscriber that writes them, and UC23 that reads them."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.application.events import EventBus
from app.core.errors import NotFoundError
from app.domain import Notification, User
from app.domain.events import AttemptAwaitingReview, AttemptGraded, CourseRevertedToDraft, LectureGenerated
from app.infrastructure.persistence.repositories import NotificationRepository


def chapter_route(course_id: int, chapter_id: int) -> str:
    """Deep link to the Next.js route ``/teacher/course/[id]/chapter/[cid]``."""
    return f"/teacher/course/{course_id}/chapter/{chapter_id}"


class NotificationSubscriber:
    """Observer: turns domain events into in-app notifications."""

    def __init__(self, bus: EventBus) -> None:
        bus.subscribe(LectureGenerated, self.on_lecture_generated)
        bus.subscribe(CourseRevertedToDraft, self.on_course_reverted)
        bus.subscribe(AttemptAwaitingReview, self.on_attempt_awaiting_review)
        bus.subscribe(AttemptGraded, self.on_attempt_graded)

    @staticmethod
    def _notify(db: Session, user_id: int, message: str, link: str | None) -> None:
        db.add(Notification(user_id=user_id, message=message[:300], link_route=link))

    def on_lecture_generated(self, e: LectureGenerated, db: Session) -> None:
        self._notify(db, e.teacher_id, f"Lecture for “{e.chapter_title}” is ready.",
                     chapter_route(e.course_id, e.chapter_id))

    def on_course_reverted(self, e: CourseRevertedToDraft, db: Session) -> None:
        self._notify(db, e.teacher_id,
                     f"“{e.course_name}” went back to draft because its content changed. Publish it again when ready.",
                     f"/teacher/course/{e.course_id}")

    def on_attempt_awaiting_review(self, e: AttemptAwaitingReview, db: Session) -> None:
        db.flush()  # the attempt gets its id here
        self._notify(db, e.teacher_id, f"{e.student_name} submitted “{e.quiz_title}” — answers need grading.",
                     f"/teacher/grading?attempt={e.attempt.id}")

    def on_attempt_graded(self, e: AttemptGraded, db: Session) -> None:
        self._notify(db, e.student_id, f"Your answers to “{e.quiz_title}” were graded: {e.score:g}%.",
                     f"/student/quiz/{e.chapter_id}")


class NotificationController:
    """UC23 Xem thông báo."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.notifications = NotificationRepository(db)

    def list_for(self, user: User) -> dict:
        rows = self.notifications.recent_for(user.id)
        return {
            "unread": len(self.notifications.unread_for(user.id)),
            "items": [
                {"id": n.id, "message": n.message, "link_route": n.link_route,
                 "read": n.read, "created_at": n.created_at.isoformat()}
                for n in rows
            ],
        }

    def mark_read(self, user: User, notification_id: int) -> None:
        n = self.notifications.get(notification_id)
        if n is None or n.user_id != user.id:
            raise NotFoundError("Notification not found.")
        n.mark_read()
        self.db.commit()

    def mark_all_read(self, user: User) -> None:
        for n in self.notifications.unread_for(user.id):
            n.mark_read()
        self.db.commit()
