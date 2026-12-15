"""P6 Theo dõi – báo cáo — UC21 Xem thống kê khóa học, UC22 Xuất báo cáo CSV."""
from __future__ import annotations

import csv
import io

from sqlalchemy.orm import Session

from app.domain import Engagement, User
from app.infrastructure.persistence.analytics import AnalyticsRepository
from app.infrastructure.persistence.repositories import ChapterRepository, CourseRepository


class ReportingController:
    def __init__(self, db: Session) -> None:
        self.courses = CourseRepository(db)
        self.chapters = ChapterRepository(db)
        self.analytics = AnalyticsRepository(db)

    # UC21
    def course_analytics(self, teacher: User, course_id: int) -> dict:
        course = self.courses.get_owned(course_id, teacher.id)
        students = self.analytics.student_rows(course.id)
        engagement = {e.value: 0 for e in Engagement}
        for s in students:
            engagement[s["state"]] += 1
        return {
            "course_id": course.id,
            "name": course.name,
            "enrolled": self.analytics.enrolled_count(course.id),
            "avg_score": self.analytics.average_score(course.id),
            "ai_questions": self.analytics.ai_question_count(course.id),
            "engagement": engagement,
            "students": students,
            "chapters": [{"id": c.id, "title": c.title, "order_index": c.order_index}
                         for c in course.ordered_chapters],
        }

    def heatmap(self, teacher: User, chapter_id: int) -> dict:
        return self.analytics.heatmap(self.chapters.get_owned(chapter_id, teacher.id))

    # UC22
    def export_csv(self, teacher: User, course_id: int) -> tuple[str, str]:
        """Return ``(filename, csv_text)``."""
        course = self.courses.get_owned(course_id, teacher.id)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Student", "Engagement", "Avg Quiz Score (%)", "AI Questions", "Completion (%)"])
        for s in self.analytics.student_rows(course.id):
            writer.writerow([s["name"], s["state"], s["score"], s["questions"], s["completion"]])
        return f"{course.name.replace(' ', '_')}_analytics.csv", buf.getvalue()
