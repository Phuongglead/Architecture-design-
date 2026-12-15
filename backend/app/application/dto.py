"""Data transfer objects: the request/response shapes of every use case.

They sit at the application boundary: routers validate input into them and
controllers return them, so the domain entities never leak to the client.
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------------- auth ----------------
class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8)
    role: str  # teacher | student


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ProfileUpdateIn(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    password: str | None = Field(default=None, min_length=8)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: EmailStr
    role: str
    initials: str
    streak_days: int = 0


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=10)
    password: str = Field(min_length=8)


# ---------------- courses / chapters ----------------
class CourseCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    chapters: int = Field(ge=1, le=50)


class CourseUpdateIn(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    avatar_name: str | None = None
    voice_persona: str | None = None


class ChapterUpdateIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    order_index: int | None = Field(default=None, ge=1)


class ChapterMoveIn(BaseModel):
    direction: int = Field(description="-1 = move up, +1 = move down")


class ChapterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    order_index: int
    script_status: str
    slide_count: int = 0
    material_count: int = 0
    has_quiz: bool = False


class AvatarConfig(BaseModel):
    avatar_name: str
    voice_persona: str


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    join_code: str
    status: str
    avatar: AvatarConfig
    chapter_count: int = 0
    enrolled: int = 0
    avg_score: float = 0.0
    ai_questions: int = 0


class CourseDetailOut(CourseOut):
    chapters: list[ChapterOut] = []


# ---------------- slides / scripts ----------------
class SlideOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_index: int
    kicker: str
    title: str
    bullets: list[str]
    script: str
    takeaways: list[str]
    html: str = ""


class SlideScriptIn(BaseModel):
    script: str


class SlideTitleIn(BaseModel):
    title: str = Field(default="", max_length=200)


class SlideHtmlIn(BaseModel):
    html: str


class SlideCreateIn(BaseModel):
    title: str = ""
    kicker: str = ""
    bullets: list[str] = []
    script: str = ""
    takeaways: list[str] = []
    html: str = ""


# ---------------- materials ----------------
class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    file_name: str
    file_type: str
    size_bytes: int
    embed_status: str
    uploaded_at: datetime


# ---------------- jobs ----------------
class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    chapter_id: int
    type: str
    status: str
    progress: int
    stage_label: str
    error: str | None = None


# ---------------- enrollment / learning ----------------
class EnrollIn(BaseModel):
    join_code: str = Field(min_length=1, max_length=12)


class EnrolledCourseOut(BaseModel):
    course_id: int
    name: str
    join_code: str
    chapter_count: int
    completion: float
    time_spent_label: str
    current: bool
    last_chapter_id: int | None = None


class ProgressSyncIn(BaseModel):
    chapter_id: int
    last_slide_index: int
    slides_visited: list[int]
    time_spent_seconds: int
    completion_percentage: float
    replayed_slide: int | None = None


class TTSIn(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    voice: str | None = None  # Orpheus persona; falls back to the course/default


class TTSOut(BaseModel):
    audio_b64: str
    timings: list[dict]  # [{word, start, end}] from Whisper; empty on browser fallback


# ---------------- quiz ----------------
class QuizQuestionIn(BaseModel):
    type: str = "mc"
    text: str
    options: list[str] = []
    correct_index: int | None = None


class QuizCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    questions: list[QuizQuestionIn] = []


class QuizQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_index: int
    type: str
    text: str
    options: list[str]
    # correct_index intentionally omitted from student-facing payloads


class QuizQuestionFullOut(QuizQuestionOut):
    """Teacher view (UC14 edit) — includes the answer key."""

    correct_index: int | None = None


class QuizOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    questions: list[QuizQuestionOut] = []


class QuizFullOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    questions: list[QuizQuestionFullOut] = []


class QuizSubmitIn(BaseModel):
    # question_id -> option index (mc), text (essay) or uploaded file key (file)
    answers: dict[str, str | int | None]


class QuizResultOut(BaseModel):
    attempt_id: int
    status: str  # pending_review | graded
    score: float | None  # None until every answer is graded (BR11)
    total: int  # auto-graded questions
    correct: int  # auto-graded questions answered correctly
    pending_review: int
    per_question: list[dict]


class UploadedAnswerOut(BaseModel):
    key: str
    file_name: str


class PendingAttemptOut(BaseModel):
    attempt_id: int
    student_name: str
    course_name: str
    chapter_title: str
    quiz_title: str
    submitted_at: datetime
    pending: int


class AnswerReviewOut(BaseModel):
    question_id: int
    type: str
    text: str
    options: list[str]
    correct_index: int | None
    response: str | int | None
    file_name: str | None = None
    awarded: float | None
    auto_graded: bool
    feedback: str


class AttemptReviewOut(BaseModel):
    attempt_id: int
    status: str
    score: float | None
    student_name: str
    quiz_title: str
    chapter_id: int
    submitted_at: datetime
    answers: list[AnswerReviewOut]


class GradeItemIn(BaseModel):
    question_id: int
    awarded: float = Field(ge=0, le=1)
    feedback: str = ""


class GradeAttemptIn(BaseModel):
    grades: list[GradeItemIn]


# ---------------- chat ----------------
class ChatAskIn(BaseModel):
    chapter_id: int
    session_id: str
    slide_index: int = 0
    question: str = Field(min_length=1)


# ---------------- analytics ----------------
class StudentStatOut(BaseModel):
    name: str
    state: str  # active | missed | finished
    score: float
    questions: int
    completion: float
