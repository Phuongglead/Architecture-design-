"""API tests for the use cases added or tightened for IT3120:
UC04 Đặt lại mật khẩu, UC07 Sắp xếp chương, UC09/BR05, UC13, UC15 nộp tệp, UC16 Chấm bài.
"""
from __future__ import annotations

import re

from tests.conftest import auth_header, enrolled_student, published_course, register

API = "/api/v1"


# ---------------- UC04 ----------------
def _reset_link(container) -> str:
    body = container.mail.outbox[-1].body
    return re.search(r"token=([\w-]+)", body).group(1)


def test_password_reset_flow(client, container):
    register(client, email="forgot@test.edu")
    r = client.post(f"{API}/auth/forgot-password", json={"email": "forgot@test.edu"})
    assert r.status_code == 202
    token = _reset_link(container)

    assert client.post(f"{API}/auth/reset-password", json={"token": token, "password": "weak"}).status_code == 422
    r = client.post(f"{API}/auth/reset-password", json={"token": token, "password": "NewPassw0rd"})
    assert r.status_code == 200
    assert client.post(f"{API}/auth/login", json={"email": "forgot@test.edu", "password": "NewPassw0rd"}).status_code == 200
    # single use (BR13)
    r = client.post(f"{API}/auth/reset-password", json={"token": token, "password": "Another1A"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_token"


def test_forgot_password_does_not_reveal_unknown_email(client, container):
    r = client.post(f"{API}/auth/forgot-password", json={"email": "nobody@test.edu"})
    assert r.status_code == 202
    assert container.mail.outbox == []


# ---------------- UC07 ----------------
def test_move_chapter(client):
    hdr = auth_header(client, email="move@test.edu")
    course = client.post(f"{API}/courses", headers=hdr, json={"name": "C", "chapters": 3}).json()
    ids = [c["id"] for c in course["chapters"]]
    r = client.post(f"{API}/courses/{course['id']}/chapters/{ids[2]}/move", headers=hdr, json={"direction": -1})
    assert r.status_code == 200
    assert [c["id"] for c in r.json()["chapters"]] == [ids[0], ids[2], ids[1]]
    r = client.post(f"{API}/courses/{course['id']}/chapters/{ids[0]}/move", headers=hdr, json={"direction": -1})
    assert r.status_code == 409


# ---------------- UC09 / BR05 ----------------
def test_editing_published_course_reverts_to_draft_and_notifies(client):
    hdr = auth_header(client, email="revert@test.edu")
    course, chapter_id, _ = published_course(client, hdr)
    slide_id = client.get(f"{API}/chapters/{chapter_id}/slides", headers=hdr).json()[0]["id"]

    client.put(f"{API}/chapters/{chapter_id}/slides/{slide_id}/script", headers=hdr, json={"script": "Changed."})

    detail = client.get(f"{API}/courses/{course['id']}", headers=hdr).json()
    assert detail["status"] == "draft"
    assert detail["chapters"][0]["script_status"] == "pending"
    feed = client.get(f"{API}/notifications", headers=hdr).json()
    assert any("went back to draft" in n["message"] for n in feed["items"])
    # students lose access until it is published again (BR18)
    stu = auth_header(client, role="student", email="late@test.edu")
    r = client.post(f"{API}/enroll", headers=stu, json={"join_code": course["join_code"]})
    assert r.status_code == 404


def test_approve_requires_slides(client):  # UC13 alt 2a
    hdr = auth_header(client, email="approve@test.edu")
    course = client.post(f"{API}/courses", headers=hdr, json={"name": "C", "chapters": 1}).json()
    r = client.post(f"{API}/chapters/{course['chapters'][0]['id']}/approve", headers=hdr)
    assert r.status_code == 409 and r.json()["error"]["code"] == "incomplete"


# ---------------- UC15 + UC16 ----------------
QUESTIONS = [
    {"type": "mc", "text": "2+2?", "options": ["3", "4"], "correct_index": 1},
    {"type": "text", "text": "Explain."},
    {"type": "file", "text": "Upload your diagram."},
]


def test_submit_with_file_then_teacher_grades(client):
    teacher = auth_header(client, email="grader@test.edu")
    course, chapter_id, quiz = published_course(client, teacher, questions=QUESTIONS)
    student = enrolled_student(client, course, email="answerer@test.edu")
    q_mc, q_text, q_file = (q["id"] for q in quiz["questions"])

    up = client.post(f"{API}/quizzes/{quiz['id']}/files", headers=student,
                     data={"question_id": str(q_file)}, files={"file": ("diagram.png", b"PNGDATA", "image/png")})
    assert up.status_code == 201
    key = up.json()["key"]

    r = client.post(f"{API}/quizzes/{quiz['id']}/submit", headers=student,
                    json={"answers": {str(q_mc): 1, str(q_text): "Because.", str(q_file): key}})
    body = r.json()
    assert body["status"] == "pending_review" and body["score"] is None and body["pending_review"] == 2

    # the teacher sees it in the queue and was notified
    pending = client.get(f"{API}/grading/pending", headers=teacher).json()
    assert len(pending) == 1 and pending[0]["pending"] == 2
    attempt_id = pending[0]["attempt_id"]
    assert any(f"attempt={attempt_id}" in (n["link_route"] or "")
               for n in client.get(f"{API}/notifications", headers=teacher).json()["items"])

    review = client.get(f"{API}/attempts/{attempt_id}", headers=teacher).json()
    file_answer = next(a for a in review["answers"] if a["question_id"] == q_file)
    assert file_answer["file_name"] == "diagram.png"
    dl = client.get(f"{API}/attempts/{attempt_id}/files/{q_file}", headers=teacher)
    assert dl.status_code == 200 and dl.content == b"PNGDATA"

    # grading only one of two pending answers is refused (UC16 alt 6a)
    r = client.post(f"{API}/attempts/{attempt_id}/grade", headers=teacher,
                    json={"grades": [{"question_id": q_text, "awarded": 1}]})
    assert r.status_code == 409

    r = client.post(f"{API}/attempts/{attempt_id}/grade", headers=teacher, json={"grades": [
        {"question_id": q_text, "awarded": 1, "feedback": "Good"},
        {"question_id": q_file, "awarded": 0.5},
    ]})
    assert r.status_code == 200, r.json()
    assert r.json()["status"] == "graded" and r.json()["score"] == 83.3  # (1 + 1 + 0.5) / 3

    assert client.get(f"{API}/grading/pending", headers=teacher).json() == []
    latest = client.get(f"{API}/chapters/{chapter_id}/quiz/my-latest", headers=student).json()
    assert latest["score"] == 83.3
    assert any(f["feedback"] == "Good" for f in latest["per_question"])
    assert any("were graded" in n["message"] for n in client.get(f"{API}/notifications", headers=student).json()["items"])


def test_other_teacher_cannot_grade(client):
    teacher = auth_header(client, email="t1@test.edu")
    course, _, quiz = published_course(client, teacher, questions=QUESTIONS[:2])
    student = enrolled_student(client, course, email="s1@test.edu")
    q_mc, q_text = (q["id"] for q in quiz["questions"])
    attempt_id = client.post(f"{API}/quizzes/{quiz['id']}/submit", headers=student,
                             json={"answers": {str(q_mc): 1, str(q_text): "x"}}).json()["attempt_id"]
    intruder = auth_header(client, email="t2@test.edu")
    r = client.post(f"{API}/attempts/{attempt_id}/grade", headers=intruder,
                    json={"grades": [{"question_id": q_text, "awarded": 1}]})
    assert r.status_code == 404
    assert client.get(f"{API}/grading/pending", headers=intruder).json() == []


def test_student_cannot_submit_someone_elses_file_key(client):
    teacher = auth_header(client, email="t3@test.edu")
    course, _, quiz = published_course(client, teacher, questions=QUESTIONS)
    student = enrolled_student(client, course, email="s3@test.edu")
    q_file = quiz["questions"][2]["id"]
    r = client.post(f"{API}/quizzes/{quiz['id']}/submit", headers=student,
                    json={"answers": {str(q_file): "answers/s999/q1/secret.pdf"}})
    assert r.status_code == 422


def test_teacher_quiz_view_includes_answer_key(client):
    teacher = auth_header(client, email="t4@test.edu")
    course, chapter_id, _ = published_course(client, teacher, questions=QUESTIONS[:1])
    full = client.get(f"{API}/chapters/{chapter_id}/quiz/full", headers=teacher).json()
    assert full["questions"][0]["correct_index"] == 1
    student = enrolled_student(client, course, email="s4@test.edu")
    assert "correct_index" not in client.get(f"{API}/chapters/{chapter_id}/quiz", headers=student).json()["questions"][0]
    assert client.get(f"{API}/chapters/{chapter_id}/quiz/full", headers=student).status_code == 403


def test_generation_waits_for_indexing(client, db_session):
    """UC11 alt 2b: no deck while a material is still being indexed."""
    from app.domain import EmbedStatus, Material

    hdr = auth_header(client, email="wait@test.edu")
    chapter_id = client.post(f"{API}/courses", headers=hdr, json={"name": "C", "chapters": 1}).json()["chapters"][0]["id"]
    db_session.add(Material(chapter_id=chapter_id, file_name="a.pdf", file_type="pdf", file_path="k",
                            embed_status=EmbedStatus.PROCESSING))
    db_session.commit()
    r = client.post(f"{API}/chapters/{chapter_id}/generate", headers=hdr)
    assert r.status_code == 409 and r.json()["error"]["code"] == "indexing"
