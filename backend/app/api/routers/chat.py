"""Boundary for UC19 Hỏi đáp với trợ giảng AI — answers stream as Server-Sent Events."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.deps import learning_controller, require_student
from app.application.dto import ChatAskIn
from app.application.learning_controller import LearningController
from app.domain import User

router = APIRouter(prefix="/chat", tags=["P5 learning"])


@router.post("/ask", summary="UC19 Hỏi đáp với trợ giảng AI")
def ask(body: ChatAskIn, student: User = Depends(require_student),
        ctl: LearningController = Depends(learning_controller)) -> StreamingResponse:
    # access and rate-limit checks run here, before the stream starts
    return StreamingResponse(ctl.ask(student, body), media_type="text/event-stream")
