"""Course creation, enrollment rules, and publish validation tests."""
from __future__ import annotations

from tests.conftest import auth_header


def _make_published_course(client, teacher_hdr):
    """Create a course, author a slide + approve, and publish it. Returns detail."""
    r = client.post("/api/v1/courses", headers=teacher_hdr, json={"name": "SE 101", "chapters": 1})
    assert r.status_code == 201
    course = r.json()
    chapter_id = course["chapters"][0]["id"]
    # add a slide then approve the script manually
    client.post(
        f"/api/v1/chapters/{chapter_id}/slides",
        headers=teacher_hdr,
        json={"title": "Intro", "bullets": ["a", "b"], "script": "Hello"},
    )
    client.post(f"/api/v1/chapters/{chapter_id}/approve", headers=teacher_hdr)
    pub = client.post(f"/api/v1/courses/{course['id']}/publish", headers=teacher_hdr)
    assert pub.status_code == 200, pub.json()
    return pub.json()


def test_create_course_generates_join_code(client):
    hdr = auth_header(client, role="teacher", email="t1@test.edu")
    r = client.post("/api/v1/courses", headers=hdr, json={"name": "My Course", "chapters": 3})
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "draft"
    assert len(body["join_code"]) == 6
    assert body["chapter_count"] == 3


def test_publish_requires_approved_scripts(client):
    hdr = auth_header(client, role="teacher", email="t2@test.edu")
    r = client.post("/api/v1/courses", headers=hdr, json={"name": "Empty", "chapters": 2})
    course_id = r.json()["id"]
    pub = client.post(f"/api/v1/courses/{course_id}/publish", headers=hdr)
    assert pub.status_code == 409
    assert pub.json()["error"]["code"] == "incomplete"


def test_enroll_with_join_code(client):
    teacher_hdr = auth_header(client, role="teacher", email="t3@test.edu")
    course = _make_published_course(client, teacher_hdr)

    student_hdr = auth_header(client, role="student", email="s3@test.edu")
    r = client.post("/api/v1/enroll", headers=student_hdr, json={"join_code": course["join_code"]})
    assert r.status_code == 201
    assert r.json()["name"] == "SE 101"


def test_duplicate_enroll_rejected(client):
    teacher_hdr = auth_header(client, role="teacher", email="t4@test.edu")
    course = _make_published_course(client, teacher_hdr)
    student_hdr = auth_header(client, role="student", email="s4@test.edu")
    client.post("/api/v1/enroll", headers=student_hdr, json={"join_code": course["join_code"]})
    r = client.post("/api/v1/enroll", headers=student_hdr, json={"join_code": course["join_code"]})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "already_enrolled"


def test_invalid_join_code_rejected(client):
    student_hdr = auth_header(client, role="student", email="s5@test.edu")
    r = client.post("/api/v1/enroll", headers=student_hdr, json={"join_code": "ZZZZZZ"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "invalid_code"


def test_cannot_enroll_in_draft_course(client):
    teacher_hdr = auth_header(client, role="teacher", email="t6@test.edu")
    r = client.post("/api/v1/courses", headers=teacher_hdr, json={"name": "Draft", "chapters": 1})
    code = r.json()["join_code"]
    student_hdr = auth_header(client, role="student", email="s6@test.edu")
    r2 = client.post("/api/v1/enroll", headers=student_hdr, json={"join_code": code})
    assert r2.status_code == 404
