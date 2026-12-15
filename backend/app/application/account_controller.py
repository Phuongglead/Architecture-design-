"""P1 Quản lý tài khoản — UC01 Đăng ký, UC02 Đăng nhập, UC04 Đặt lại mật khẩu, UC05 Cập nhật hồ sơ.

UC03 Đăng xuất is client-side (the browser drops the token, or the idle timer
does it); the server side of it is token expiry (BR14).
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.application.dto import TokenOut, UserOut
from app.core.config import Settings
from app.core.errors import BusinessRuleViolation, ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    hash_password,
    hash_reset_token,
    new_reset_token,
    verify_password,
)
from app.domain import Role, User
from app.infrastructure.mail.mail_service import IMailService, Mail
from app.infrastructure.persistence.repositories import UserRepository


class AccountController:
    def __init__(self, db: Session, mail: IMailService, settings: Settings) -> None:
        self.db = db
        self.mail = mail
        self.settings = settings
        self.users = UserRepository(db)

    def _session_for(self, user: User) -> TokenOut:
        return TokenOut(access_token=create_access_token(user.id, user.role), user=UserOut.model_validate(user))

    # UC01
    def register(self, name: str, email: str, password: str, role: str) -> TokenOut:
        role = role.lower()
        if role not in (Role.TEACHER, Role.STUDENT):
            raise BusinessRuleViolation("Role must be teacher or student.", code="bad_role")
        User.check_password_policy(password)  # BR01
        if self.users.find_by_email(email):  # BR02
            raise ConflictError(
                "This email is already registered. Please log in or use a different email.",
                code="email_taken",
            )
        user = self.users.add(
            User(name=name.strip(), email=email.lower(), password_hash=hash_password(password), role=role)
        )
        self.db.commit()
        return self._session_for(user)

    # UC02
    def login(self, email: str, password: str) -> TokenOut:
        user = self.users.find_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            # same message for both cases so emails cannot be probed (NFR-SEC-04)
            raise UnauthorizedError("Invalid email or password.", code="invalid_credentials")
        user.record_login()
        self.db.commit()
        return self._session_for(user)

    # UC04 steps 1–3
    def request_password_reset(self, email: str) -> None:
        user = self.users.find_by_email(email)
        if user is None:
            return  # do not reveal whether the email exists (NFR-SEC-04)
        token, token_hash = new_reset_token()
        user.issue_reset_token(token_hash, timedelta(minutes=self.settings.reset_token_minutes))
        self.db.commit()
        link = f"{self.settings.frontend_url}/reset-password?token={token}"
        self.mail.send(Mail(
            to=user.email,
            subject="Reset your AI Lecturer password",
            body=(
                f"Hello {user.name},\n\nOpen this link to choose a new password:\n{link}\n\n"
                f"The link works once and expires in {self.settings.reset_token_minutes} minutes. "
                "If you did not ask for it, ignore this email."
            ),
        ))

    # UC04 steps 4–6
    def reset_password(self, token: str, new_password: str) -> None:
        token_hash = hash_reset_token(token)
        user = self.users.find_by_reset_token(token_hash)
        if user is None or not user.can_reset_with(token_hash):
            raise BusinessRuleViolation("This reset link is invalid or has expired.", code="invalid_token")
        User.check_password_policy(new_password)
        user.change_password(hash_password(new_password))
        self.db.commit()

    # UC05
    def update_profile(self, user: User, name: str | None, password: str | None) -> UserOut:
        if name is not None and name.strip():
            user.name = name.strip()
        if password is not None:
            User.check_password_policy(password)
            user.change_password(hash_password(password))
        self.db.commit()
        self.db.refresh(user)
        return UserOut.model_validate(user)
