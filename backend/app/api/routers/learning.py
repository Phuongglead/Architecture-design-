"""Boundary for UC18 Học bài giảng."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import learning_controller, require_student
from app.application.dto import ProgressSyncIn, TTSIn, TTSOut
from app.application.learning_controller import LearningController
from app.domain import User

router = APIRouter(prefix="/learn", tags=["P5 learning"])


@router.post("/tts", response_model=TTSOut)
def tts(body: TTSIn, student: User = Depends(require_student),
        ctl: LearningController = Depends(learning_controller)) -> TTSOut:
    """Server-side narration (only when the Groq TTS subsystem is enabled)."""
    return ctl.narrate(body.text, body.voice)


@router.get("/courses/{course_id}")
def course_overview(course_id: int, student: User = Depends(require_student),
                    ctl: LearningController = Depends(learning_controller)) -> dict:
    return ctl.course_overview(student, course_id)


@router.get("/chapters/{chapter_id}", summary="UC18 Học bài giảng")
def chapter_content(chapter_id: int, student: User = Depends(require_student),
                    ctl: LearningController = Depends(learning_controller)) -> dict:
    return ctl.chapter_content(student, chapter_id)


@router.post("/progress", summary="UC18 Đồng bộ tiến độ")
def sync_progress(body: ProgressSyncIn, student: User = Depends(require_student),
                  ctl: LearningController = Depends(learning_controller)) -> dict:
    return ctl.sync_progress(student, body)
