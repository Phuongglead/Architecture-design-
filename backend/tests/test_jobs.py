"""Background jobs: storage + parsing subsystems, ingestion, generation, idempotency, recovery.

Kịch bản kiểm thử UC10 (tải lên & lập chỉ mục) và UC11 (sinh bài giảng), cùng
NFR-REL-01 (tác vụ không mất khi khởi động lại).
"""
from __future__ import annotations

import io
import json

import pytest
from sqlalchemy import func, select

from app.domain import DocumentChunk, EmbedStatus, Job, JobStatus, JobType, Material, ScriptStatus, Slide
from app.infrastructure.parsing.document_parser import DocumentParserFactory, TextChunker
from app.infrastructure.storage.file_storage import IFileStorage, LocalFileStorage
from tests.conftest import auth_header


def _docx_bytes(text: str) -> bytes:
    from docx import Document

    doc = Document()
    for line in text.split("\n"):
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_chapter(client, hdr) -> int:
    r = client.post("/api/v1/courses", headers=hdr, json={"name": "SE 101", "chapters": 1})
    assert r.status_code == 201
    return r.json()["chapters"][0]["id"]


def _upload(client, hdr, chapter_id, name="notes.docx", data=None):
    data = data if data is not None else _docx_bytes("Software engineering is the study of building software.")
    return client.post(f"/api/v1/chapters/{chapter_id}/materials", headers=hdr,
                       files={"file": (name, data, "application/octet-stream")})


# ---------------- storage + parsing subsystems ----------------
def test_local_storage_roundtrip_and_word_parser(tmp_path):
    storage = LocalFileStorage(str(tmp_path))
    key = storage.write(IFileStorage.new_key("chapter_1", "notes.docx"), _docx_bytes("Hello world.\nSecond line."))
    assert storage.exists(key)
    text = DocumentParserFactory.for_file_type("doc").extract_text(storage.read(key))
    assert "Hello world." in text
    storage.delete(key)
    assert not storage.exists(key)
    storage.delete(key)  # deleting a missing key is a no-op (idempotent jobs)


def test_local_storage_key_cannot_escape_root(tmp_path):
    with pytest.raises(ValueError):
        LocalFileStorage(str(tmp_path)).write("../escape.txt", b"x")


@pytest.mark.parametrize("name,expected", [("a.pdf", "pdf"), ("b.DOCX", "doc"), ("c.ppt", "ppt")])
def test_parser_factory_maps_extensions(name, expected):
    assert DocumentParserFactory.file_type_for(name) == expected


def test_chunker_splits_on_paragraph_boundaries():
    text = "\n".join(["word " * 80] * 3)
    chunks = TextChunker(target_words=120).split(text)
    assert len(chunks) == 3 and all(len(c.split()) == 80 for c in chunks)


# ---------------- UC10 ingestion ----------------
def test_upload_rejects_unsupported_type(client):
    hdr = auth_header(client, email="badtype@test.edu")
    r = _upload(client, hdr, _make_chapter(client, hdr), name="virus.exe", data=b"MZ")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "bad_type"


def test_upload_enqueues_ingestion_and_indexes_chunks(client, db_session):
    hdr = auth_header(client, email="ingest@test.edu")
    chapter_id = _make_chapter(client, hdr)
    assert _upload(client, hdr, chapter_id).status_code == 201

    material = db_session.scalar(select(Material).where(Material.chapter_id == chapter_id))
    assert material.embed_status == EmbedStatus.EMBEDDED
    n = db_session.scalar(select(func.count(DocumentChunk.id)).where(DocumentChunk.material_id == material.id))
    assert n >= 1
    job = db_session.scalar(select(Job).where(Job.type == JobType.INGESTION))
    assert job.status == JobStatus.DONE


def test_ingestion_is_idempotent_under_redispatch(client, db_session, container):
    hdr = auth_header(client, email="idem@test.edu")
    chapter_id = _make_chapter(client, hdr)
    _upload(client, hdr, chapter_id)
    material = db_session.scalar(select(Material).where(Material.chapter_id == chapter_id))
    job = db_session.scalar(select(Job).where(Job.type == JobType.INGESTION))

    def chunk_count() -> int:
        return db_session.scalar(select(func.count(DocumentChunk.id)).where(DocumentChunk.material_id == material.id))

    first = chunk_count()
    job.status = JobStatus.QUEUED
    material.embed_status = EmbedStatus.PENDING
    db_session.commit()
    container.processor.dispatch(job.id)
    db_session.expire_all()
    assert chunk_count() == first


def test_done_job_skips_on_duplicate_delivery(client, db_session, container):
    hdr = auth_header(client, email="dup@test.edu")
    _upload(client, hdr, _make_chapter(client, hdr))
    job = db_session.scalar(select(Job).where(Job.type == JobType.INGESTION))
    attempts = job.attempts
    container.processor.dispatch(job.id)
    db_session.expire_all()
    assert db_session.get(Job, job.id).attempts == attempts


def test_recover_pending_reruns_stranded_job(client, db_session, container):
    hdr = auth_header(client, email="recover@test.edu")
    chapter_id = _make_chapter(client, hdr)
    job = Job(chapter_id=chapter_id, type=JobType.INGESTION, status=JobStatus.PROCESSING)
    db_session.add(job)
    db_session.commit()

    container.processor.recover_pending()

    db_session.expire_all()
    assert db_session.get(Job, job.id).status == JobStatus.DONE


# ---------------- UC11 generation ----------------
def test_generation_replaces_slides_and_notifies(client, db_session):
    hdr = auth_header(client, email="gen@test.edu")
    chapter_id = _make_chapter(client, hdr)
    r = client.post(f"/api/v1/chapters/{chapter_id}/generate", headers=hdr)
    assert r.status_code == 202

    slides = db_session.scalars(select(Slide).where(Slide.chapter_id == chapter_id).order_by(Slide.order_index)).all()
    assert slides and all(s.title.strip() and s.script.strip() for s in slides)
    chapters = client.get("/api/v1/courses", headers=hdr).json()
    assert chapters  # course still listed
    status = client.get(f"/api/v1/chapters/{chapter_id}/job", headers=hdr).json()
    assert status["status"] == "done"
    feed = client.get("/api/v1/notifications", headers=hdr).json()
    assert feed["unread"] == 1 and "is ready" in feed["items"][0]["message"]


def test_title_falls_back_to_html_heading(client, db_session, container, monkeypatch):
    deck = json.dumps([{"html": '<div><h2 class="sl-title">Derived Title</h2></div>', "script": "Narration."}])
    monkeypatch.setattr(container.llm, "complete", lambda *a, **k: deck)
    hdr = auth_header(client, email="fallback@test.edu")
    chapter_id = _make_chapter(client, hdr)
    assert client.post(f"/api/v1/chapters/{chapter_id}/generate", headers=hdr).status_code == 202
    assert db_session.scalar(select(Slide).where(Slide.chapter_id == chapter_id)).title == "Derived Title"


def test_generation_failure_returns_chapter_to_pending(client, db_session, container, monkeypatch):
    """UC11 alt 5a / BR17: after the retries are spent the job fails and the chapter is pending again."""
    monkeypatch.setattr(container.llm, "complete", lambda *a, **k: "not json")
    hdr = auth_header(client, email="fail@test.edu")
    chapter_id = _make_chapter(client, hdr)
    client.post(f"/api/v1/chapters/{chapter_id}/generate", headers=hdr)

    job = client.get(f"/api/v1/chapters/{chapter_id}/job", headers=hdr).json()
    assert job["status"] == "failed"
    db_session.expire_all()
    from app.domain import Chapter
    assert db_session.get(Chapter, chapter_id).script_status == ScriptStatus.PENDING
    assert db_session.get(Job, job["id"]).attempts == container.settings.job_max_attempts
