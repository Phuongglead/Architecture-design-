"""Boundary for P2 Quản lý khóa học (UC06–UC09)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import course_controller, require_teacher
from app.application.course_controller import CourseController
from app.application.dto import (
    AvatarConfig,
    ChapterMoveIn,
    ChapterUpdateIn,
    CourseCreateIn,
    CourseDetailOut,
    CourseOut,
    CourseUpdateIn,
)
from app.domain import User

router = APIRouter(prefix="/courses", tags=["P2 courses"])


@router.get("", response_model=list[CourseOut])
def list_courses(teacher: User = Depends(require_teacher),
                 ctl: CourseController = Depends(course_controller)) -> list[CourseOut]:
    return ctl.list_courses(teacher)


@router.post("", response_model=CourseDetailOut, status_code=201, summary="UC06 Tạo khóa học")
def create_course(body: CourseCreateIn, teacher: User = Depends(require_teacher),
                  ctl: CourseController = Depends(course_controller)) -> CourseDetailOut:
    return ctl.create_course(teacher, body.name, body.chapters)


@router.get("/{course_id}", response_model=CourseDetailOut)
def get_course(course_id: int, teacher: User = Depends(require_teacher),
               ctl: CourseController = Depends(course_controller)) -> CourseDetailOut:
    return ctl.get_course(teacher, course_id)


@router.patch("/{course_id}", response_model=CourseDetailOut)
def update_course(course_id: int, body: CourseUpdateIn, teacher: User = Depends(require_teacher),
                  ctl: CourseController = Depends(course_controller)) -> CourseDetailOut:
    return ctl.update_course(teacher, course_id, body.name, body.avatar_name, body.voice_persona)


@router.put("/{course_id}/avatar", response_model=CourseDetailOut, summary="UC08 Cấu hình giảng viên ảo")
def configure_avatar(course_id: int, body: AvatarConfig, teacher: User = Depends(require_teacher),
                     ctl: CourseController = Depends(course_controller)) -> CourseDetailOut:
    return ctl.configure_avatar(teacher, course_id, body.avatar_name, body.voice_persona)


@router.post("/{course_id}/chapters", response_model=CourseDetailOut, status_code=201, summary="UC07 Thêm chương")
def add_chapter(course_id: int, teacher: User = Depends(require_teacher),
                ctl: CourseController = Depends(course_controller)) -> CourseDetailOut:
    return ctl.add_chapter(teacher, course_id)


@router.patch("/{course_id}/chapters/{chapter_id}", response_model=CourseDetailOut, summary="UC07 Sửa chương")
def update_chapter(course_id: int, chapter_id: int, body: ChapterUpdateIn,
                   teacher: User = Depends(require_teacher),
                   ctl: CourseController = Depends(course_controller)) -> CourseDetailOut:
    return ctl.update_chapter(teacher, course_id, chapter_id, body.title, body.order_index)


@router.post("/{course_id}/chapters/{chapter_id}/move", response_model=CourseDetailOut,
             summary="UC07 Sắp xếp chương")
def move_chapter(course_id: int, chapter_id: int, body: ChapterMoveIn,
                 teacher: User = Depends(require_teacher),
                 ctl: CourseController = Depends(course_controller)) -> CourseDetailOut:
    return ctl.move_chapter(teacher, course_id, chapter_id, body.direction)


@router.delete("/{course_id}/chapters/{chapter_id}", status_code=204, response_model=None,
               summary="UC07 Xóa chương")
def delete_chapter(course_id: int, chapter_id: int, teacher: User = Depends(require_teacher),
                   ctl: CourseController = Depends(course_controller)) -> None:
    ctl.delete_chapter(teacher, course_id, chapter_id)


@router.post("/{course_id}/publish", response_model=CourseDetailOut, summary="UC09 Xuất bản khóa học")
def publish_course(course_id: int, teacher: User = Depends(require_teacher),
                   ctl: CourseController = Depends(course_controller)) -> CourseDetailOut:
    return ctl.publish(teacher, course_id)


@router.delete("/{course_id}", status_code=204, response_model=None)
def delete_course(course_id: int, teacher: User = Depends(require_teacher),
                  ctl: CourseController = Depends(course_controller)) -> None:
    ctl.delete_course(teacher, course_id)
