"""Value sets of the domain.

Stored as plain strings (portable across SQLite/Postgres); ``StrEnum`` members
compare equal to those strings, so ``course.status == CourseStatus.DRAFT``
works on rows read back from the database.
"""
from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    TEACHER = "teacher"
    STUDENT = "student"


class CourseStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"


class ScriptStatus(StrEnum):
    """Lecture state of a chapter (UC11–UC13)."""

    PENDING = "pending"
    PROCESSING = "processing"
    APPROVED = "approved"


class JobStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class JobType(StrEnum):
    SCRIPT_GENERATION = "script_generation"
    INGESTION = "ingestion"


class EmbedStatus(StrEnum):
    """Indexing state of an uploaded material (UC10)."""

    PENDING = "pending"
    PROCESSING = "processing"
    EMBEDDED = "embedded"
    FAILED = "failed"


class QuestionType(StrEnum):
    MULTIPLE_CHOICE = "mc"
    ESSAY = "text"
    FILE_UPLOAD = "file"


class AttemptStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    GRADED = "graded"


class Engagement(StrEnum):
    """Per-student engagement state shown in analytics (BR15)."""

    ACTIVE = "active"
    MISSED = "missed"
    FINISHED = "finished"
