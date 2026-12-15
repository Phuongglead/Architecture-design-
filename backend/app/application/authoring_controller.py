"""P3 Biên soạn bài giảng — UC10 Tải lên tài liệu, UC11 Sinh bài giảng bằng AI,
UC12 Chỉnh sửa slide và kịch bản, UC13 Duyệt bài giảng."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.application.dto import JobOut, MaterialOut, SlideOut
from app.application.events import EventBus
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, PayloadTooLargeError
from app.domain import Chapter, EmbedStatus, Job, JobType, Material, User
from app.infrastructure.messaging.job_queue import IJobQueue
from app.infrastructure.parsing.document_parser import DocumentParserFactory
from app.infrastructure.persistence.repositories import ChapterRepository, JobRepository, MaterialRepository
from app.infrastructure.storage.file_storage import IFileStorage


class AuthoringController:
    def __init__(
        self, db: Session, storage: IFileStorage, queue: IJobQueue, bus: EventBus, settings: Settings
    ) -> None:
        self.db = db
        self.storage = storage
        self.queue = queue
        self.bus = bus
        self.settings = settings
        self.chapters = ChapterRepository(db)
        self.materials = MaterialRepository(db)
        self.jobs = JobRepository(db)

    def _chapter(self, teacher: User, chapter_id: int) -> Chapter:
        return self.chapters.get_owned(chapter_id, teacher.id)

    def _commit(self, chapter: Chapter) -> None:
        # editing an approved chapter may revert a published course (BR05)
        self.bus.publish_from(self.db, chapter.course)
        self.db.commit()

    def _enqueue(self, chapter: Chapter, job_type: JobType) -> Job:
        job = self.jobs.add(Job.queue(chapter.id, job_type))
        self._commit(chapter)
        self.db.refresh(job)
        self.queue.enqueue(job.id)
        return job

    # ---------------- UC12 ----------------
    def list_slides(self, teacher: User, chapter_id: int) -> list[SlideOut]:
        return [SlideOut.model_validate(s) for s in self._chapter(teacher, chapter_id).ordered_slides]

    def add_slide(self, teacher: User, chapter_id: int, **fields) -> SlideOut:
        chapter = self._chapter(teacher, chapter_id)
        slide = chapter.add_slide(**fields)
        self._commit(chapter)
        self.db.refresh(slide)
        return SlideOut.model_validate(slide)

    def edit_slide(self, teacher: User, chapter_id: int, slide_id: int, *, script: str | None = None,
                   title: str | None = None, html: str | None = None) -> SlideOut:
        chapter = self._chapter(teacher, chapter_id)
        slide = chapter.slide(slide_id)
        if script is not None:
            slide.edit_script(script)
        if title is not None:
            slide.edit_title(title)
        if html is not None:
            slide.edit_html(html)
        self._commit(chapter)
        self.db.refresh(slide)
        return SlideOut.model_validate(slide)

    def delete_slide(self, teacher: User, chapter_id: int, slide_id: int) -> None:
        chapter = self._chapter(teacher, chapter_id)
        chapter.remove_slide(chapter.slide(slide_id))
        self._commit(chapter)

    # ---------------- UC11 ----------------
    def generate_lecture(self, teacher: User, chapter_id: int) -> JobOut:
        chapter = self._chapter(teacher, chapter_id)
        if any(m.embed_status in (EmbedStatus.PENDING, EmbedStatus.PROCESSING) for m in chapter.materials):
            # UC11 alt 2b: wait for indexing, or the deck would ignore that material
            raise ConflictError("Materials are still being indexed. Try again in a moment.", code="indexing")
        chapter.start_generation()  # → PROCESSING; rejects a second concurrent run
        return JobOut.model_validate(self._enqueue(chapter, JobType.SCRIPT_GENERATION))

    def latest_job(self, teacher: User, chapter_id: int) -> JobOut | None:
        self._chapter(teacher, chapter_id)
        job = self.jobs.latest_for_chapter(chapter_id)
        return JobOut.model_validate(job) if job else None

    # ---------------- UC13 ----------------
    def approve(self, teacher: User, chapter_id: int) -> JobOut:
        chapter = self._chapter(teacher, chapter_id)
        chapter.approve()
        self._commit(chapter)
        return JobOut(id=0, chapter_id=chapter.id, type="manual_approval", status="done",
                      progress=100, stage_label="Approved manually", error=None)

    # ---------------- UC10 ----------------
    def list_materials(self, teacher: User, chapter_id: int) -> list[MaterialOut]:
        return [MaterialOut.model_validate(m) for m in self._chapter(teacher, chapter_id).materials]

    def upload_material(self, teacher: User, chapter_id: int, filename: str, data: bytes) -> MaterialOut:
        chapter = self._chapter(teacher, chapter_id)
        file_type = DocumentParserFactory.file_type_for(filename)  # BR07 format
        if len(data) > self.settings.max_upload_mb * 1024 * 1024:  # BR07 size
            raise PayloadTooLargeError(
                f"File is too large. Maximum allowed size is {self.settings.max_upload_mb} MB."
            )
        key = self.storage.write(IFileStorage.new_key(f"chapter_{chapter.id}", filename), data)
        material = Material(file_name=filename, file_type=file_type, file_path=key, size_bytes=len(data))
        chapter.materials.append(material)
        self._enqueue(chapter, JobType.INGESTION)  # «include» extract & index, off the request path
        self.db.refresh(material)
        return MaterialOut.model_validate(material)

    def delete_material(self, teacher: User, chapter_id: int, material_id: int) -> None:
        chapter = self._chapter(teacher, chapter_id)
        material = self.materials.get(material_id)
        if material is None or material.chapter_id != chapter.id:
            raise NotFoundError("Material not found.")
        self.storage.delete(material.file_path)
        self.materials.delete(material)  # chunks go with it (composition)
        self.db.commit()
