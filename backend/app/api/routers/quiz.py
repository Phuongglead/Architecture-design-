"""Boundary for P4 Kiểm tra – đánh giá (UC14–UC16)."""
from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response

from app.api.deps import assessment_controller, get_current_user, require_student, require_teacher
from app.application.assessment_controller import AssessmentController
from app.application.dto import (
    AttemptReviewOut,
    GradeAttemptIn,
    PendingAttemptOut,
    QuizCreateIn,
    QuizFullOut,
    QuizOut,
    QuizResultOut,
    QuizSubmitIn,
    UploadedAnswerOut,
)
from app.domain import User

router = APIRouter(tags=["P4 assessment"])


# ---------------- UC14 ----------------
@router.post("/chapters/{chapter_id}/quizzes", response_model=QuizOut, status_code=201,
             summary="UC14 Soạn bài kiểm tra")
def create_quiz(chapter_id: int, body: QuizCreateIn, teacher: User = Depends(require_teacher),
                ctl: AssessmentController = Depends(assessment_controller)) -> QuizOut:
    return ctl.create_quiz(teacher, chapter_id, body.title, body.questions)


@router.delete("/quizzes/{quiz_id}", status_code=204, response_model=None)
def delete_quiz(quiz_id: int, teacher: User = Depends(require_teacher),
                ctl: AssessmentController = Depends(assessment_controller)) -> None:
    ctl.delete_quiz(teacher, quiz_id)


@router.get("/chapters/{chapter_id}/quiz/full", response_model=QuizFullOut | None)
def quiz_with_answers(chapter_id: int, teacher: User = Depends(require_teacher),
                      ctl: AssessmentController = Depends(assessment_controller)) -> QuizFullOut | None:
    """Teacher view with the answer key, used to edit a quiz."""
    return ctl.quiz_for_teacher(teacher, chapter_id)


# ---------------- UC15 ----------------
@router.get("/chapters/{chapter_id}/quiz", response_model=QuizOut | None)
def chapter_quiz(chapter_id: int, user: User = Depends(get_current_user),
                 ctl: AssessmentController = Depends(assessment_controller)) -> QuizOut | None:
    return ctl.quiz_for_chapter(user, chapter_id)


@router.post("/quizzes/{quiz_id}/files", response_model=UploadedAnswerOut, status_code=201,
             summary="UC15 Tải tệp trả lời")
async def upload_answer_file(quiz_id: int, question_id: int = Form(...), file: UploadFile = File(...),
                             student: User = Depends(require_student),
                             ctl: AssessmentController = Depends(assessment_controller)) -> UploadedAnswerOut:
    data = await file.read()
    return ctl.upload_answer_file(student, quiz_id, question_id, file.filename or "answer", data)


@router.post("/quizzes/{quiz_id}/submit", response_model=QuizResultOut, summary="UC15 Làm bài kiểm tra")
def submit_quiz(quiz_id: int, body: QuizSubmitIn, student: User = Depends(require_student),
                ctl: AssessmentController = Depends(assessment_controller)) -> QuizResultOut:
    return ctl.submit(student, quiz_id, body.answers)


@router.get("/chapters/{chapter_id}/quiz/my-latest", response_model=QuizResultOut | None)
def my_latest_attempt(chapter_id: int, student: User = Depends(require_student),
                      ctl: AssessmentController = Depends(assessment_controller)) -> QuizResultOut | None:
    return ctl.latest_attempt(student, chapter_id)


# ---------------- UC16 ----------------
@router.get("/grading/pending", response_model=list[PendingAttemptOut], summary="UC16 Danh sách bài chờ chấm")
def pending_attempts(teacher: User = Depends(require_teacher),
                     ctl: AssessmentController = Depends(assessment_controller)) -> list[PendingAttemptOut]:
    return ctl.pending_attempts(teacher)


@router.get("/attempts/{attempt_id}", response_model=AttemptReviewOut)
def attempt_review(attempt_id: int, user: User = Depends(get_current_user),
                   ctl: AssessmentController = Depends(assessment_controller)) -> AttemptReviewOut:
    return ctl.attempt_review(user, attempt_id)


@router.post("/attempts/{attempt_id}/grade", response_model=AttemptReviewOut, summary="UC16 Chấm bài tự luận")
def grade_attempt(attempt_id: int, body: GradeAttemptIn, teacher: User = Depends(require_teacher),
                  ctl: AssessmentController = Depends(assessment_controller)) -> AttemptReviewOut:
    return ctl.grade(teacher, attempt_id, body.grades)


@router.get("/attempts/{attempt_id}/files/{question_id}")
def answer_file(attempt_id: int, question_id: int, user: User = Depends(get_current_user),
                ctl: AssessmentController = Depends(assessment_controller)) -> Response:
    name, data = ctl.answer_file(user, attempt_id, question_id)
    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )
