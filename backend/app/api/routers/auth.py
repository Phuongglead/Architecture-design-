"""Boundary for P1 Quản lý tài khoản (UC01, UC02, UC04, UC05)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import account_controller, get_current_user
from app.application.account_controller import AccountController
from app.application.dto import (
    ForgotPasswordIn,
    LoginIn,
    ProfileUpdateIn,
    RegisterIn,
    ResetPasswordIn,
    TokenOut,
    UserOut,
)
from app.domain import User

router = APIRouter(prefix="/auth", tags=["P1 accounts"])


@router.post("/register", response_model=TokenOut, status_code=201, summary="UC01 Đăng ký")
def register(body: RegisterIn, ctl: AccountController = Depends(account_controller)) -> TokenOut:
    return ctl.register(body.name, body.email, body.password, body.role)


@router.post("/login", response_model=TokenOut, summary="UC02 Đăng nhập")
def login(body: LoginIn, ctl: AccountController = Depends(account_controller)) -> TokenOut:
    return ctl.login(body.email, body.password)


@router.post("/forgot-password", status_code=202, summary="UC04 Đặt lại mật khẩu (gửi liên kết)")
def forgot_password(body: ForgotPasswordIn, ctl: AccountController = Depends(account_controller)) -> dict:
    ctl.request_password_reset(body.email)
    return {"message": "If the email is registered, a reset link has been sent."}


@router.post("/reset-password", summary="UC04 Đặt lại mật khẩu (đặt mật khẩu mới)")
def reset_password(body: ResetPasswordIn, ctl: AccountController = Depends(account_controller)) -> dict:
    ctl.reset_password(body.token, body.password)
    return {"message": "Your password has been reset. Please log in."}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


@router.patch("/me", response_model=UserOut, summary="UC05 Cập nhật hồ sơ")
def update_me(
    body: ProfileUpdateIn,
    user: User = Depends(get_current_user),
    ctl: AccountController = Depends(account_controller),
) -> UserOut:
    return ctl.update_profile(user, body.name, body.password)
