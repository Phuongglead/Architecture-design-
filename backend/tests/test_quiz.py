"""Quiz creation, MC auto-grading, retake, and progress tests."""
from __future__ import annotations

from tests.conftest import auth_header


def _published_course_with_quiz(client, teacher_hdr):
    r = client.post("/api/v1/courses", headers=teacher_hdr, json={"name": "Quiz Course", "chapters": 1})
    course = r.json()
    chapter_id = course["chapters"][0]["id"]
    client.post(
        f"/api/v1/chapters/{chapter_id}/slides",
        headers=teacher_hdr,
        json={"title": "S", "bullets": ["x"], "script": "y"},
    )
    quiz = client.post(
        f"/api/v1/chapters/{chapter_id}/quizzes",
        headers=teacher_hdr,
        json={
            "title": "Q1",
            "questions": [
                {"type": "mc", "text": "2+2?", "options": ["3", "4", "5"], "correct_index": 1},
                {"type": "mc", "text": "Sky colour?", "options": ["blue", "green"], "correct_index": 0},
                {"type": "text", "text": "Explain."},
            ],
        },
    )
    assert quiz.status_code == 201, quiz.json()
    client.post(f"/api/v1/chapters/{chapter_id}/approve", headers=teacher_hdr)
    client.post(f"/api/v1/courses/{course['id']}/publish", headers=teacher_hdr)
    return course, chapter_id, quiz.json()


def test_mc_quiz_validation(client):
    hdr = auth_header(client, role="teacher", email="qv@test.edu")
    r = client.post("/api/v1/courses", headers=hdr, json={"name": "C", "chapters": 1})
    chapter_id = r.json()["chapters"][0]["id"]
    bad = client.post(
        f"/api/v1/chapters/{chapter_id}/quizzes",
        headers=hdr,
        json={"title": "Bad", "questions": [{"type": "mc", "text": "?", "options": ["only one"], "correct_index": 0}]},
    )
    assert bad.status_code == 422


def test_quiz_autograde_and_retake(client):
    teacher_hdr = auth_header(client, role="teacher", email="qt@test.edu")
    course, chapter_id, quiz = _published_course_with_quiz(client, teacher_hdr)
    student_hdr = auth_header(client, role="student", email="qs@test.edu")
    client.post("/api/v1/enroll", headers=student_hdr, json={"join_code": course["join_code"]})

    qids = [q["id"] for q in quiz["questions"]]
    # both MC right; the essay awaits the teacher, so no score yet (BR11)
    r = client.post(
        f"/api/v1/quizzes/{quiz['id']}/submit",
        headers=student_hdr,
        json={"answers": {str(qids[0]): 1, str(qids[1]): 0, str(qids[2]): "free text"}},
    )
    assert r.status_code == 200, r.json()
    body = r.json()
    assert body["status"] == "pending_review"
    assert body["score"] is None
    assert body["total"] == 2
    assert body["correct"] == 2
    assert body["pending_review"] == 1

    # retake with one MC wrong and the essay left blank: a blank essay earns 0
    # without review, so the attempt is graded at once -> 1 of 3 = 33.3%
    r2 = client.post(
        f"/api/v1/quizzes/{quiz['id']}/submit",
        headers=student_hdr,
        json={"answers": {str(qids[0]): 0, str(qids[1]): 0, str(qids[2]): ""}},
    )
    assert r2.json()["status"] == "graded"
    assert r2.json()["score"] == 33.3


def test_progress_sync_and_streak(client):
    teacher_hdr = auth_header(client, role="teacher", email="pt@test.edu")
    course, chapter_id, _ = _published_course_with_quiz(client, teacher_hdr)
    student_hdr = auth_header(client, role="student", email="ps@test.edu")
    client.post("/api/v1/enroll", headers=student_hdr, json={"join_code": course["join_code"]})

    r = client.post(
        "/api/v1/learn/progress",
        headers=student_hdr,
        json={
            "chapter_id": chapter_id,
            "last_slide_index": 0,
            "slides_visited": [0],
            "time_spent_seconds": 120,
            "completion_percentage": 100.0,
        },
    )
    assert r.status_code == 200
    assert r.json()["completion"] == 100.0

    dash = client.get("/api/v1/dashboard", headers=student_hdr)
    assert dash.status_code == 200
    assert dash.json()["streak_days"] == 1
