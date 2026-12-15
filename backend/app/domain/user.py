"""User account (UC01–UC05)."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.errors import BusinessRuleViolation
from app.domain.base import Base, utcnow
from app.domain.enums import Role

if TYPE_CHECKING:
    from app.domain.course import Course

# BR01: at least 8 characters, one uppercase letter and one digit.
_PASSWORD_POLICY = re.compile(r"^(?=.*[A-Z])(?=.*\d).{8,}$")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # learning streak (students)
    streak_days: Mapped[int] = mapped_column(Integer, default=0)
    streak_last_date: Mapped[str | None] = mapped_column(String(10), nullable=True)  # YYYY-MM-DD
    # UC04: only the SHA-256 of the emailed token is kept
    reset_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reset_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    courses: Mapped[list["Course"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )

    # ---------------- queries ----------------
    @property
    def initials(self) -> str:
        parts = [p for p in self.name.split() if p]
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    @property
    def is_teacher(self) -> bool:
        return self.role == Role.TEACHER

    @property
    def is_student(self) -> bool:
        return self.role == Role.STUDENT

    # ---------------- rules ----------------
    @staticmethod
    def check_password_policy(plain: str) -> None:
        if not _PASSWORD_POLICY.match(plain):
            raise BusinessRuleViolation(
                "Password must be at least 8 characters and include one uppercase letter and one digit.",
                code="weak_password",
            )

    # ---------------- behaviour ----------------
    def record_login(self, now: datetime | None = None) -> None:
        self.last_login_at = now or utcnow()

    def change_password(self, new_hash: str) -> None:
        self.password_hash = new_hash
        self.reset_token_hash = None
        self.reset_token_expires_at = None

    def issue_reset_token(self, token_hash: str, valid_for: timedelta, now: datetime | None = None) -> None:
        self.reset_token_hash = token_hash
        self.reset_token_expires_at = (now or utcnow()) + valid_for

    def can_reset_with(self, token_hash: str, now: datetime | None = None) -> bool:
        if not self.reset_token_hash or self.reset_token_hash != token_hash:
            return False
        expires = self.reset_token_expires_at
        if expires is None:
            return False
        if expires.tzinfo is None:  # SQLite returns naive datetimes
            expires = expires.replace(tzinfo=timezone.utc)
        return (now or utcnow()) < expires

    def record_learning_activity(self, today: date) -> None:
        """Extend the daily learning streak (FR-81)."""
        key = today.isoformat()
        if self.streak_last_date == key:
            return
        yesterday = (today - timedelta(days=1)).isoformat()
        self.streak_days = (self.streak_days or 0) + 1 if self.streak_last_date == yesterday else 1
        self.streak_last_date = key
