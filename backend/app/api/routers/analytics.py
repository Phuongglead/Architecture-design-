"""Boundary for P6 Theo dõi – báo cáo (UC21, UC22)."""
from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends
from fastapi.responses import Response

from app.api.deps import reporting_controller, require_teacher
from app.application.reporting_controller import ReportingController
from app.domain import User

router = APIRouter(prefix="/analytics", tags=["P6 reporting"])


@router.get("/courses/{course_id}", summary="UC21 Xem thống kê khóa học")
def course_analytics(course_id: int, teacher: User = Depends(require_teacher),
                     ctl: ReportingController = Depends(reporting_controller)) -> dict:
    return ctl.course_analytics(teacher, course_id)


@router.get("/chapters/{chapter_id}/heatmap")
def chapter_heatmap(chapter_id: int, teacher: User = Depends(require_teacher),
                    ctl: ReportingController = Depends(reporting_controller)) -> dict:
    return ctl.heatmap(teacher, chapter_id)


@router.get("/courses/{course_id}/export.csv", summary="UC22 Xuất báo cáo CSV")
def export_csv(course_id: int, teacher: User = Depends(require_teacher),
               ctl: ReportingController = Depends(reporting_controller)) -> Response:
    filename, text = ctl.export_csv(teacher, course_id)
    return Response(
        content=text,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
