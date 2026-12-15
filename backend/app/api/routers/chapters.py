"""Boundary for P3 Biên soạn bài giảng — slides, generation, approval (UC11–UC13)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import authoring_controller, require_teacher
from app.application.authoring_controller import AuthoringController
from app.application.dto import JobOut, SlideCreateIn, SlideHtmlIn, SlideOut, SlideScriptIn, SlideTitleIn
from app.domain import User

router = APIRouter(prefix="/chapters", tags=["P3 authoring"])


@router.get("/{chapter_id}/slides", response_model=list[SlideOut])
def list_slides(chapter_id: int, teacher: User = Depends(require_teacher),
                ctl: AuthoringController = Depends(authoring_controller)) -> list[SlideOut]:
    return ctl.list_slides(teacher, chapter_id)


@router.post("/{chapter_id}/slides", response_model=SlideOut, status_code=201, summary="UC12 Thêm slide")
def add_slide(chapter_id: int, body: SlideCreateIn, teacher: User = Depends(require_teacher),
              ctl: AuthoringController = Depends(authoring_controller)) -> SlideOut:
    return ctl.add_slide(teacher, chapter_id, **body.model_dump())


@router.put("/{chapter_id}/slides/{slide_id}/script", response_model=SlideOut, summary="UC12 Sửa kịch bản")
def save_script(chapter_id: int, slide_id: int, body: SlideScriptIn, teacher: User = Depends(require_teacher),
                ctl: AuthoringController = Depends(authoring_controller)) -> SlideOut:
    return ctl.edit_slide(teacher, chapter_id, slide_id, script=body.script)


@router.put("/{chapter_id}/slides/{slide_id}/html", response_model=SlideOut)
def save_html(chapter_id: int, slide_id: int, body: SlideHtmlIn, teacher: User = Depends(require_teacher),
              ctl: AuthoringController = Depends(authoring_controller)) -> SlideOut:
    return ctl.edit_slide(teacher, chapter_id, slide_id, html=body.html)


@router.put("/{chapter_id}/slides/{slide_id}/title", response_model=SlideOut)
def save_title(chapter_id: int, slide_id: int, body: SlideTitleIn, teacher: User = Depends(require_teacher),
               ctl: AuthoringController = Depends(authoring_controller)) -> SlideOut:
    return ctl.edit_slide(teacher, chapter_id, slide_id, title=body.title)


@router.delete("/{chapter_id}/slides/{slide_id}", status_code=204, response_model=None)
def delete_slide(chapter_id: int, slide_id: int, teacher: User = Depends(require_teacher),
                 ctl: AuthoringController = Depends(authoring_controller)) -> None:
    ctl.delete_slide(teacher, chapter_id, slide_id)


@router.post("/{chapter_id}/generate", response_model=JobOut, status_code=202,
             summary="UC11 Sinh bài giảng bằng AI")
def generate_lecture(chapter_id: int, teacher: User = Depends(require_teacher),
                     ctl: AuthoringController = Depends(authoring_controller)) -> JobOut:
    return ctl.generate_lecture(teacher, chapter_id)


@router.post("/{chapter_id}/approve", response_model=JobOut, summary="UC13 Duyệt bài giảng")
def approve(chapter_id: int, teacher: User = Depends(require_teacher),
            ctl: AuthoringController = Depends(authoring_controller)) -> JobOut:
    return ctl.approve(teacher, chapter_id)


@router.get("/{chapter_id}/job", response_model=JobOut | None)
def latest_job(chapter_id: int, teacher: User = Depends(require_teacher),
               ctl: AuthoringController = Depends(authoring_controller)) -> JobOut | None:
    return ctl.latest_job(teacher, chapter_id)
