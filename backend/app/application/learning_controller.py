"""P5 Học tập — UC17 Tham gia khóa học, UC18 Học bài giảng,
UC19 Hỏi đáp với trợ giảng AI, UC20 Xem bảng điều khiển học tập."""
from __future__ import annotations

import base64
import json
from collections.abc import Callable, Iterator
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.application import presenters
from app.application.dto import (
    ChatAskIn,
    EnrolledCourseOut,
    MaterialOut,
    ProgressSyncIn,
    SlideOut,
    TTSOut,
)
from app.core.config import Settings
from app.core.errors import (
    BusinessRuleViolation,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    RateLimitedError,
)
from app.domain import AIChatLog, Chapter, Course, Enrollment, StudentProgress, User, utcnow
from app.infrastructure.ai import prompts
from app.infrastructure.ai.llm import ILLMService, LLMUnavailable
from app.infrastructure.ai.retriever import IRetriever
from app.infrastructure.ai.tts import ITextToSpeech
from app.infrastructure.persistence.analytics import AnalyticsRepository
from app.infrastructure.persistence.repositories import (
    ChapterRepository,
    ChatLogRepository,
    CourseRepository,
    EnrollmentRepository,
    ProgressRepository,
)


class LearningController:
    def __init__(
        self,
        db: Session,
        llm: ILLMService,
        retriever: IRetriever,
        tts: ITextToSpeech | None,
        settings: Settings,
        session_factory: Callable[[], Session],
    ) -> None:
        self.db = db
        self.llm = llm
        self.retriever = retriever
        self.tts = tts
        self.settings = settings
        self.session_factory = session_factory
        self.courses = CourseRepository(db)
        self.chapters = ChapterRepository(db)
        self.enrollments = EnrollmentRepository(db)
        self.progress = ProgressRepository(db)
        self.chat_logs = ChatLogRepository(db)
        self.analytics = AnalyticsRepository(db)

    # ---------------- access rule (BR18) ----------------
    def _open_course(self, student: User, course_id: int) -> Course:
        course = self.courses.get(course_id)
        if course is None or not course.is_published:
            raise NotFoundError("Course not found.")
        if not course.is_enrolled(student.id):
            raise ForbiddenError("You are not enrolled in this course.", code="not_enrolled")
        return course

    def _open_chapter(self, student: User, chapter_id: int) -> Chapter:
        chapter = self.chapters.get_or_raise(chapter_id)
        self._open_course(student, chapter.course_id)
        return chapter

    def _enrolled_out(self, enr: Enrollment) -> EnrolledCourseOut:
        course = enr.course
        return EnrolledCourseOut(
            course_id=course.id, name=course.name, join_code=course.join_code,
            chapter_count=len(course.chapters),
            completion=self.analytics.completion(enr.student_id, course.id),
            time_spent_label=presenters.time_label(self.analytics.time_spent_seconds(enr.student_id, course.id)),
            current=enr.last_chapter_id is not None, last_chapter_id=enr.last_chapter_id,
        )

    # ---------------- UC17 ----------------
    def my_courses(self, student: User) -> list[EnrolledCourseOut]:
        return [self._enrolled_out(e) for e in self.enrollments.list_for_student(student.id)]

    def join_course(self, student: User, join_code: str) -> EnrolledCourseOut:
        course = self.courses.find_by_join_code(join_code)
        if course is None or not course.is_published:
            raise NotFoundError("Invalid course code. Please check the code and try again.", code="invalid_code")
        if course.is_enrolled(student.id):
            raise ConflictError("You are already enrolled in this course.", code="already_enrolled")
        enr = Enrollment(student_id=student.id)
        course.enrollments.append(enr)
        self.db.commit()
        self.db.refresh(enr)
        return self._enrolled_out(enr)

    # ---------------- UC18 ----------------
    def course_overview(self, student: User, course_id: int) -> dict:
        course = self._open_course(student, course_id)
        chapters = []
        for ch in course.ordered_chapters:
            prog = self.progress.find(student.id, ch.id)
            chapters.append({**presenters.chapter_out(self.analytics, ch).model_dump(),
                             "completion": prog.completion_percentage if prog else 0.0})
        return {"id": course.id, "name": course.name,
                "avatar": presenters.avatar_of(course).model_dump(), "chapters": chapters}

    def chapter_content(self, student: User, chapter_id: int) -> dict:
        chapter = self._open_chapter(student, chapter_id)
        course = chapter.course
        enr = self.enrollments.find(student.id, course.id)
        if enr:
            enr.touch(chapter.id)  # UC18 step 2
            self.db.commit()
        prog = self.progress.find(student.id, chapter.id)
        _, has_quiz = self.analytics.chapter_stats(chapter)
        return {
            "id": chapter.id, "title": chapter.title, "course_id": course.id, "course_name": course.name,
            "avatar": presenters.avatar_of(course).model_dump(),
            "slides": [SlideOut.model_validate(s).model_dump() for s in chapter.ordered_slides],
            "materials": [MaterialOut.model_validate(m).model_dump() for m in chapter.materials],
            "has_quiz": has_quiz,
            "last_slide_index": prog.last_slide_index if prog else 0,
            "completion": prog.completion_percentage if prog else 0.0,
        }

    def sync_progress(self, student: User, body: ProgressSyncIn) -> dict:
        chapter = self._open_chapter(student, body.chapter_id)
        prog = self.progress.find(student.id, chapter.id)
        if prog is None:
            prog = self.progress.add(StudentProgress.start(student.id, chapter.id))
        prog.sync(body.last_slide_index, body.slides_visited, body.time_spent_seconds,
                  body.completion_percentage, body.replayed_slide)  # BR16
        student.record_learning_activity(utcnow().date())
        self.db.commit()
        return {"ok": True, "completion": prog.completion_percentage}

    def narrate(self, text: str, voice: str | None) -> TTSOut:
        if self.tts is None:
            raise BusinessRuleViolation("Server TTS is not enabled.", code="tts_disabled")
        voice = voice if voice in self.settings.tts_voices else None
        wav, timings = self.tts.synthesize(text, voice=voice)
        return TTSOut(audio_b64=base64.b64encode(wav).decode(), timings=timings)

    # ---------------- UC19 ----------------
    def ask(self, student: User, body: ChatAskIn) -> Iterator[str]:
        """Return a Server-Sent-Events stream: ``sources``, then ``delta``s, then ``done``."""
        chapter = self._open_chapter(student, body.chapter_id)
        start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        if self.chat_logs.count_since(student.id, start_of_day) >= self.settings.daily_qa_limit:  # BR12
            raise RateLimitedError("You have reached your daily question limit. It resets tomorrow.")

        passages = self.retriever.retrieve(self.db, chapter.id, body.question, k=4)
        slide = next((s for s in chapter.slides if s.order_index == body.slide_index), None)
        slide_ctx = prompts.slide_context(slide.title, slide.bullets, slide.script, slide.order_index) if slide else ""
        user_msg = prompts.qa_user(body.question, passages, slide_ctx)
        sources = [label for label, _ in passages][:3]
        log = AIChatLog(session_id=body.session_id, student_id=student.id, chapter_id=chapter.id,
                        slide_index=body.slide_index, question=body.question, response="")
        return self._answer_stream(sources, user_msg, log)

    def _answer_stream(self, sources: list[str], user_msg: str, log: AIChatLog) -> Iterator[str]:
        yield f"event: sources\ndata: {json.dumps(sources)}\n\n"
        collected: list[str] = []
        try:
            for delta in self.llm.stream(prompts.QA_SYSTEM, [{"role": "user", "content": user_msg}], max_tokens=600):
                collected.append(delta)
                yield f"event: delta\ndata: {json.dumps(delta)}\n\n"
        except LLMUnavailable:
            msg = "AI Q&A is temporarily unavailable. Please try again later."
            yield f"event: error\ndata: {json.dumps(msg)}\n\n"
            return
        log.response = "".join(collected).strip()
        if log.response:
            # the request session is closing while we stream, so log with a fresh one
            db = self.session_factory()
            try:
                db.add(log)
                db.commit()
            finally:
                db.close()
        yield 'event: done\ndata: ""\n\n'

    # ---------------- UC20 ----------------
    def dashboard(self, student: User) -> dict:
        courses = [e.course for e in self.enrollments.list_for_student(student.id)]
        summaries, total, completed = [], 0, 0
        for course in courses:
            total += len(course.chapters)
            completed += self.analytics.completed_chapters(student.id, course.id)
            summaries.append({
                "course_id": course.id, "name": course.name,
                "completion": self.analytics.completion(student.id, course.id),
                "time_spent_label": presenters.time_label(self.analytics.time_spent_seconds(student.id, course.id)),
            })
        return {
            "chapters_completed": completed, "chapters_total": total, "streak_days": student.streak_days,
            "courses": summaries, "quiz_history": self.analytics.quiz_history(student.id, courses),
        }

    def suggestions(self, student: User) -> dict:
        lines = [
            f"- {e.course.name}: {self.analytics.completion(student.id, e.course_id)}% complete, "
            f"average quiz score {self.analytics.average_score(e.course_id, student.id)}%."
            for e in self.enrollments.list_for_student(student.id)
        ]
        summary = "\n".join(lines) or "The student has not started any course yet."
        try:
            raw = self.llm.complete(prompts.SUGGEST_SYSTEM, prompts.suggest_user(summary), max_tokens=240)
            items = [ln.strip(" -•\t") for ln in raw.splitlines() if ln.strip()][:3]
        except LLMUnavailable:
            items = []
        if not items:  # UC20 alt 3a
            items = (["Keep your streak going — review your most recent chapter today."] if lines
                     else ["Start your first lecture to get personalised recommendations."])
        return {"suggestions": items}
