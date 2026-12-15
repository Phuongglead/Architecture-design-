"""Entity → DTO assembly shared by several controllers."""
from __future__ import annotations

from app.application.dto import AvatarConfig, ChapterOut, CourseDetailOut, CourseOut
from app.domain import Chapter, Course
from app.infrastructure.persistence.analytics import AnalyticsRepository


def avatar_of(course: Course) -> AvatarConfig:
    return AvatarConfig(avatar_name=course.avatar_name, voice_persona=course.voice_persona)


def chapter_out(analytics: AnalyticsRepository, chapter: Chapter) -> ChapterOut:
    slide_count, has_quiz = analytics.chapter_stats(chapter)
    return ChapterOut(
        id=chapter.id,
        title=chapter.title,
        order_index=chapter.order_index,
        script_status=chapter.script_status,
        slide_count=slide_count,
        material_count=len(chapter.materials),
        has_quiz=has_quiz,
    )


def course_out(analytics: AnalyticsRepository, course: Course) -> CourseOut:
    return CourseOut(
        id=course.id,
        name=course.name,
        join_code=course.join_code,
        status=course.status,
        avatar=avatar_of(course),
        chapter_count=len(course.chapters),
        enrolled=analytics.enrolled_count(course.id),
        avg_score=analytics.average_score(course.id),
        ai_questions=analytics.ai_question_count(course.id),
    )


def course_detail(analytics: AnalyticsRepository, course: Course) -> CourseDetailOut:
    return CourseDetailOut(
        **course_out(analytics, course).model_dump(),
        chapters=[chapter_out(analytics, c) for c in course.ordered_chapters],
    )


def time_label(seconds: int) -> str:
    h, m = divmod(seconds // 60, 60)
    return f"{h}h {m}m" if h else f"{m}m"
