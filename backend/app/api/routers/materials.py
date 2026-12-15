"""Boundary for UC10 Tải lên tài liệu."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.deps import authoring_controller, require_teacher
from app.application.authoring_controller import AuthoringController
from app.application.dto import MaterialOut
from app.domain import User

router = APIRouter(prefix="/chapters", tags=["P3 authoring"])


@router.get("/{chapter_id}/materials", response_model=list[MaterialOut])
def list_materials(chapter_id: int, teacher: User = Depends(require_teacher),
                   ctl: AuthoringController = Depends(authoring_controller)) -> list[MaterialOut]:
    return ctl.list_materials(teacher, chapter_id)


@router.post("/{chapter_id}/materials", response_model=MaterialOut, status_code=201,
             summary="UC10 Tải lên tài liệu")
async def upload_material(chapter_id: int, file: UploadFile = File(...),
                          teacher: User = Depends(require_teacher),
                          ctl: AuthoringController = Depends(authoring_controller)) -> MaterialOut:
    data = await file.read()
    return ctl.upload_material(teacher, chapter_id, file.filename or "upload", data)


@router.delete("/{chapter_id}/materials/{material_id}", status_code=204, response_model=None)
def delete_material(chapter_id: int, material_id: int, teacher: User = Depends(require_teacher),
                    ctl: AuthoringController = Depends(authoring_controller)) -> None:
    ctl.delete_material(teacher, chapter_id, material_id)
