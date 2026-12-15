"""P2 Quản lý khóa học — UC06 Tạo khóa học, UC07 Quản lý chương,
UC08 Cấu hình giảng viên ảo, UC09 Xuất bản khóa học."""
from __future__ import annotations

import random
import string

from sqlalchemy.orm import Session

from app.application import presenters
from app.application.dto import CourseDetailOut, CourseOut
from app.application.events import EventBus
from app.domain import Course, CourseStatus, User
from app.infrastructure.persistence.analytics import AnalyticsRepository
from app.infrastructure.persistence.repositories import CourseRepository


class CourseController:
    def __init__(self, db: Session, bus: EventBus) -> None:
        self.db = db
        self.bus = bus
        self.courses = CourseRepository(db)
        self.analytics = AnalyticsRepository(db)

    def _save(self, course: Course) -> CourseDetailOut:
        self.bus.publish_from(self.db, course)
        self.db.commit()
        self.db.refresh(course)
        return presenters.course_detail(self.analytics, course)

    def _new_join_code(self) -> str:
        """BR03: 6 characters A–Z/0–9, unique."""
        alphabet = string.ascii_uppercase + string.digits
        while True:
            code = "".join(random.choices(alphabet, k=6))
            if not self.courses.join_code_exists(code):
                return code

    def list_courses(self, teacher: User) -> list[CourseOut]:
        return [presenters.course_out(self.analytics, c) for c in self.courses.list_by_owner(teacher.id)]

    def get_course(self, teacher: User, course_id: int) -> CourseDetailOut:
        return presenters.course_detail(self.analytics, self.courses.get_owned(course_id, teacher.id))

    # UC06
    def create_course(self, teacher: User, name: str, chapter_count: int) -> CourseDetailOut:
        course = Course(
            owner_id=teacher.id, name=name.strip(), join_code=self._new_join_code(), status=CourseStatus.DRAFT
        )
        self.courses.add(course)
        for _ in range(chapter_count):
            course.add_chapter()
        return self._save(course)

    def update_course(self, teacher: User, course_id: int, name: str | None,
                      avatar_name: str | None, voice_persona: str | None) -> CourseDetailOut:
        course = self.courses.get_owned(course_id, teacher.id)
        if name is not None:
            course.rename(name)  # BR06
        if avatar_name is not None or voice_persona is not None:
            course.configure_avatar(avatar_name or course.avatar_name, voice_persona or course.voice_persona)
        return self._save(course)

    # UC08
    def configure_avatar(self, teacher: User, course_id: int, avatar_name: str, voice_persona: str) -> CourseDetailOut:
        course = self.courses.get_owned(course_id, teacher.id)
        course.configure_avatar(avatar_name, voice_persona)
        return self._save(course)

    # UC07
    def add_chapter(self, teacher: User, course_id: int) -> CourseDetailOut:
        course = self.courses.get_owned(course_id, teacher.id)
        course.add_chapter()
        return self._save(course)

    def update_chapter(self, teacher: User, course_id: int, chapter_id: int,
                       title: str | None, order_index: int | None) -> CourseDetailOut:
        course = self.courses.get_owned(course_id, teacher.id)
        chapter = course.chapter(chapter_id)
        if title is not None:
            chapter.rename(title)
        if order_index is not None:
            chapter.order_index = order_index
        return self._save(course)

    def move_chapter(self, teacher: User, course_id: int, chapter_id: int, direction: int) -> CourseDetailOut:
        course = self.courses.get_owned(course_id, teacher.id)
        course.move_chapter(course.chapter(chapter_id), direction)
        return self._save(course)

    def delete_chapter(self, teacher: User, course_id: int, chapter_id: int) -> None:
        course = self.courses.get_owned(course_id, teacher.id)
        course.remove_chapter(course.chapter(chapter_id))
        self.db.commit()

    # UC09
    def publish(self, teacher: User, course_id: int) -> CourseDetailOut:
        course = self.courses.get_owned(course_id, teacher.id)
        course.publish()  # BR04 — raises CourseNotReady listing the blocking chapters
        return self._save(course)

    def delete_course(self, teacher: User, course_id: int) -> None:
        self.courses.delete(self.courses.get_owned(course_id, teacher.id))
        self.db.commit()
