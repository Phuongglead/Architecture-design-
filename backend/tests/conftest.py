"""Pytest fixtures.

Each test gets an isolated in-memory database and a fresh composition root
(``bootstrap.configure``) wired for testing: offline AI, console mail, files in
a temp directory, and a synchronous job queue so job side effects are visible
as soon as the request returns.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import bootstrap
from app.core.config import settings
from app.core.database import Base
from app.main import app


@pytest.fixture()
def engine():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    import app.domain  # noqa: F401 - register entities

    Base.metadata.create_all(bind=eng)
    yield eng
    Base.metadata.drop_all(bind=eng)


@pytest.fixture()
def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture()
def db_session(session_factory):
    """A session for arranging data and asserting on it (expire_all() to re-read)."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def container(session_factory, tmp_path):
    test_settings = settings.model_copy(update={
        "upload_dir": str(tmp_path),
        "ai_provider": "offline",
        "tts_provider": "browser",
        "mail_backend": "console",
    })
    c = bootstrap.configure(settings=test_settings, session_factory=session_factory, synchronous_jobs=True)
    yield c
    bootstrap._container = None


@pytest.fixture()
def client(container):
    with TestClient(app) as c:
        yield c


def register(client, role="teacher", email=None, password="Passw0rd", name=None):
    email = email or f"{role}@test.edu"
    return client.post(
        "/api/v1/auth/register",
        json={"name": name or f"Test {role}", "email": email, "password": password, "role": role},
    )


def auth_header(client, role="teacher", email=None, password="Passw0rd"):
    email = email or f"{role}@test.edu"
    resp = register(client, role=role, email=email, password=password)
    if resp.status_code == 409:
        resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ---------------- shared scenario helpers ----------------
def published_course(client, teacher_hdr, *, questions=None, name="Course"):
    """Create a 1-chapter course with an approved slide (+ optional quiz) and publish it.

    Returns ``(course_json, chapter_id, quiz_json_or_None)``.
    """
    course = client.post("/api/v1/courses", headers=teacher_hdr, json={"name": name, "chapters": 1}).json()
    chapter_id = course["chapters"][0]["id"]
    client.post(f"/api/v1/chapters/{chapter_id}/slides", headers=teacher_hdr,
                json={"title": "S1", "bullets": ["x"], "script": "Narration."})
    quiz = None
    if questions is not None:
        r = client.post(f"/api/v1/chapters/{chapter_id}/quizzes", headers=teacher_hdr,
                        json={"title": "Q1", "questions": questions})
        assert r.status_code == 201, r.json()
        quiz = r.json()
    assert client.post(f"/api/v1/chapters/{chapter_id}/approve", headers=teacher_hdr).status_code == 200
    r = client.post(f"/api/v1/courses/{course['id']}/publish", headers=teacher_hdr)
    assert r.status_code == 200, r.json()
    return r.json(), chapter_id, quiz


def enrolled_student(client, course_json, email="student@test.edu"):
    hdr = auth_header(client, role="student", email=email)
    r = client.post("/api/v1/enroll", headers=hdr, json={"join_code": course_json["join_code"]})
    assert r.status_code == 201, r.json()
    return hdr
