"""Boundary for UC23 Xem thông báo."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, notification_controller
from app.application.notifications import NotificationController
from app.domain import User

router = APIRouter(prefix="/notifications", tags=["P6 reporting"])


@router.get("", summary="UC23 Xem thông báo")
def list_notifications(user: User = Depends(get_current_user),
                       ctl: NotificationController = Depends(notification_controller)) -> dict:
    return ctl.list_for(user)


@router.post("/read-all", status_code=204, response_model=None)
def mark_all_read(user: User = Depends(get_current_user),
                  ctl: NotificationController = Depends(notification_controller)) -> None:
    ctl.mark_all_read(user)


@router.post("/{notification_id}/read", status_code=204, response_model=None)
def mark_read(notification_id: int, user: User = Depends(get_current_user),
              ctl: NotificationController = Depends(notification_controller)) -> None:
    ctl.mark_read(user, notification_id)
