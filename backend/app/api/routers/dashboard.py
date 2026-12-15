"""Boundary for UC20 Xem bảng điều khiển học tập."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import learning_controller, require_student
from app.application.learning_controller import LearningController
from app.domain import User

router = APIRouter(prefix="/dashboard", tags=["P5 learning"])


@router.get("", summary="UC20 Xem bảng điều khiển học tập")
def dashboard(student: User = Depends(require_student),
              ctl: LearningController = Depends(learning_controller)) -> dict:
    return ctl.dashboard(student)


@router.get("/suggestions")
def suggestions(student: User = Depends(require_student),
                ctl: LearningController = Depends(learning_controller)) -> dict:
    return ctl.suggestions(student)
