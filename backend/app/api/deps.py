"""FastAPI dependencies: session, current user, role guards, controller factories."""
from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.application.account_controller import AccountController
from app.application.assessment_controller import AssessmentController
from app.application.authoring_controller import AuthoringController
from app.application.course_controller import CourseController
from app.application.learning_controller import LearningController
from app.application.notifications import NotificationController
from app.application.reporting_controller import ReportingController
from app.bootstrap import Container, get_container
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.domain import Role, User


def get_db() -> Generator[Session, None, None]:
    """Request-scoped unit of work."""
    db = get_container().session_factory()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    expired = UnauthorizedError("Your session has expired. Please log in again.")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise expired
    payload = decode_access_token(authorization.split(" ", 1)[1].strip())
    if not payload or "sub" not in payload:
        raise expired
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise expired
    return user


def _require(role: Role):
    def guard(user: User = Depends(get_current_user)) -> User:
        if user.role != role:
            raise ForbiddenError("You do not have permission to access this page.")
        return user

    return guard


require_teacher = _require(Role.TEACHER)
require_student = _require(Role.STUDENT)


def _c() -> Container:
    return get_container()


def account_controller(db: Session = Depends(get_db), c: Container = Depends(_c)) -> AccountController:
    return AccountController(db, c.mail, c.settings)


def course_controller(db: Session = Depends(get_db), c: Container = Depends(_c)) -> CourseController:
    return CourseController(db, c.bus)


def authoring_controller(db: Session = Depends(get_db), c: Container = Depends(_c)) -> AuthoringController:
    return AuthoringController(db, c.storage, c.queue, c.bus, c.settings)


def assessment_controller(db: Session = Depends(get_db), c: Container = Depends(_c)) -> AssessmentController:
    return AssessmentController(db, c.storage, c.bus, c.settings)


def learning_controller(db: Session = Depends(get_db), c: Container = Depends(_c)) -> LearningController:
    return LearningController(db, c.llm, c.retriever, c.tts, c.settings, c.session_factory)


def reporting_controller(db: Session = Depends(get_db)) -> ReportingController:
    return ReportingController(db)


def notification_controller(db: Session = Depends(get_db)) -> NotificationController:
    return NotificationController(db)
