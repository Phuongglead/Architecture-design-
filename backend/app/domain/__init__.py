"""Domain layer: entity classes with their business rules and state machines.

Importing this package registers every entity on ``Base.metadata``.
"""
from app.domain.assessment import (
    EssayQuestion,
    FileUploadQuestion,
    GradeResult,
    MultipleChoiceQuestion,
    Question,
    Quiz,
    QuizAnswer,
    QuizAttempt,
)
from app.domain.base import Base, utcnow
from app.domain.course import Chapter, Course, CourseNotReady, Slide
from app.domain.enums import (
    AttemptStatus,
    CourseStatus,
    EmbedStatus,
    Engagement,
    JobStatus,
    JobType,
    QuestionType,
    Role,
    ScriptStatus,
)
from app.domain.job import Job
from app.domain.learning import AIChatLog, Enrollment, StudentProgress
from app.domain.material import DocumentChunk, Material
from app.domain.notification import Notification
from app.domain.user import User

__all__ = [
    "AIChatLog",
    "AttemptStatus",
    "Base",
    "Chapter",
    "Course",
    "CourseNotReady",
    "CourseStatus",
    "DocumentChunk",
    "EmbedStatus",
    "Engagement",
    "Enrollment",
    "EssayQuestion",
    "FileUploadQuestion",
    "GradeResult",
    "Job",
    "JobStatus",
    "JobType",
    "Material",
    "MultipleChoiceQuestion",
    "Notification",
    "Question",
    "QuestionType",
    "Quiz",
    "QuizAnswer",
    "QuizAttempt",
    "Role",
    "ScriptStatus",
    "Slide",
    "StudentProgress",
    "User",
    "utcnow",
]
