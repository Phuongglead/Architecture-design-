"""Boundary for UC17 Tham gia khóa học."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import learning_controller, require_student
from app.application.dto import EnrolledCourseOut, EnrollIn
from app.application.learning_controller import LearningController
from app.domain import User

router = APIRouter(prefix="/enroll", tags=["P5 learning"])


@router.get("", response_model=list[EnrolledCourseOut])
def my_courses(student: User = Depends(require_student),
               ctl: LearningController = Depends(learning_controller)) -> list[EnrolledCourseOut]:
    return ctl.my_courses(student)


@router.post("", response_model=EnrolledCourseOut, status_code=201, summary="UC17 Tham gia khóa học")
def join_course(body: EnrollIn, student: User = Depends(require_student),
                ctl: LearningController = Depends(learning_controller)) -> EnrolledCourseOut:
    return ctl.join_course(student, body.join_code)
