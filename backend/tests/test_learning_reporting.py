"""API tests for P5 Học tập (UC18–UC20) and P6 Theo dõi – báo cáo (UC21–UC22)."""
from __future__ import annotations

from sqlalchemy import select

from app.domain import AIChatLog, DocumentChunk, User
from tests.conftest import auth_header, enrolled_student, published_course

API = "/api/v1"


def _setup(client, db_session, n_students=1):
    teacher = auth_header(client, email="rep-t@test.edu")
    course, chapter_id, _ = published_course(client, teacher, name="Reporting 101")
    db_session.add(DocumentChunk(chapter_id=chapter_id, chunk_index=0, source_label="notes · part 1",
                                 content="A boundary class models the interaction between actors and the system."))
    db_session.commit()
    students = [enrolled_student(client, course, email=f"rep-s{i}@test.edu") for i in range(n_students)]
    return teacher, course, chapter_id, students


# ---------------- UC18 ----------------
def test_chapter_content_and_resume_pointer(client, db_session):
    _, course, chapter_id, (student,) = _setup(client, db_session)
    overview = client.get(f"{API}/learn/courses/{course['id']}", headers=student).json()
    assert overview["chapters"][0]["id"] == chapter_id and overview["chapters"][0]["completion"] == 0.0

    content = client.get(f"{API}/learn/chapters/{chapter_id}", headers=student).json()
    assert content["slides"][0]["script"] == "Narration." and content["has_quiz"] is False
    mine = client.get(f"{API}/enroll", headers=student).json()
    assert mine[0]["last_chapter_id"] == chapter_id  # "Continue" resumes here


def test_progress_is_monotonic_and_records_replays(client, db_session):  # BR16
    _, _, chapter_id, (student,) = _setup(client, db_session)
    body = {"chapter_id": chapter_id, "last_slide_index": 0, "slides_visited": [0],
            "time_spent_seconds": 60, "completion_percentage": 100.0}
    client.post(f"{API}/learn/progress", headers=student, json=body)
    r = client.post(f"{API}/learn/progress", headers=student,
                    json={**body, "time_spent_seconds": 10, "completion_percentage": 20.0, "replayed_slide": 0})
    assert r.json()["completion"] == 100.0


def test_unenrolled_student_cannot_open_chapter(client, db_session):  # BR18
    _, _, chapter_id, _ = _setup(client, db_session)
    outsider = auth_header(client, role="student", email="outsider@test.edu")
    assert client.get(f"{API}/learn/chapters/{chapter_id}", headers=outsider).status_code == 403


def test_server_tts_disabled_by_default(client, db_session):
    _, _, _, (student,) = _setup(client, db_session)
    r = client.post(f"{API}/learn/tts", headers=student, json={"text": "hello"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "tts_disabled"


# ---------------- UC19 ----------------
def test_ask_streams_sources_answer_and_logs(client, db_session):
    _, _, chapter_id, (student,) = _setup(client, db_session)
    r = client.post(f"{API}/chat/ask", headers=student, json={
        "chapter_id": chapter_id, "session_id": "s1", "slide_index": 0, "question": "What is a boundary class?"})
    assert r.status_code == 200
    text = r.text
    assert text.index("event: sources") < text.index("event: delta") < text.index("event: done")
    assert r"notes \u00b7 part 1" in text  # the source label, JSON-escaped
    db_session.expire_all()
    log = db_session.scalar(select(AIChatLog).where(AIChatLog.session_id == "s1"))
    assert log is not None and log.response


def test_ask_rate_limited(client, db_session, container):  # BR12
    _, _, chapter_id, (student,) = _setup(client, db_session)
    user = db_session.scalar(select(User).where(User.email == "rep-s0@test.edu"))
    db_session.add_all([
        AIChatLog(session_id="x", student_id=user.id, chapter_id=chapter_id, question="q", response="a")
        for _ in range(container.settings.daily_qa_limit)
    ])
    db_session.commit()
    r = client.post(f"{API}/chat/ask", headers=student, json={
        "chapter_id": chapter_id, "session_id": "s2", "question": "one more?"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limited"


# ---------------- UC20 ----------------
def test_dashboard_and_suggestions(client, db_session):
    _, _, chapter_id, (student,) = _setup(client, db_session)
    client.post(f"{API}/learn/progress", headers=student, json={
        "chapter_id": chapter_id, "last_slide_index": 0, "slides_visited": [0],
        "time_spent_seconds": 600, "completion_percentage": 100.0})
    dash = client.get(f"{API}/dashboard", headers=student).json()
    assert dash["chapters_completed"] == 1 and dash["chapters_total"] == 1
    assert dash["courses"][0]["completion"] == 100.0 and dash["courses"][0]["time_spent_label"] == "10m"
    tips = client.get(f"{API}/dashboard/suggestions", headers=student).json()["suggestions"]
    assert 1 <= len(tips) <= 3


# ---------------- UC21 / UC22 ----------------
def test_course_analytics_heatmap_and_csv(client, db_session):
    teacher, course, chapter_id, students = _setup(client, db_session, n_students=2)
    client.post(f"{API}/learn/progress", headers=students[0], json={
        "chapter_id": chapter_id, "last_slide_index": 0, "slides_visited": [0], "time_spent_seconds": 30,
        "completion_percentage": 100.0, "replayed_slide": 0})
    client.post(f"{API}/chat/ask", headers=students[1], json={
        "chapter_id": chapter_id, "session_id": "h", "slide_index": 0, "question": "boundary?"})

    data = client.get(f"{API}/analytics/courses/{course['id']}", headers=teacher).json()
    assert data["enrolled"] == 2 and data["ai_questions"] == 1
    assert data["engagement"] == {"active": 1, "missed": 0, "finished": 1}  # BR15

    heat = client.get(f"{API}/analytics/chapters/{chapter_id}/heatmap", headers=teacher).json()
    assert heat == {"slides": ["S1"], "replay": [1], "question": [1]}

    csv = client.get(f"{API}/analytics/courses/{course['id']}/export.csv", headers=teacher)
    assert csv.status_code == 200 and csv.headers["content-type"].startswith("text/csv")
    lines = csv.text.strip().splitlines()
    assert lines[0].startswith("Student,Engagement") and len(lines) == 3


def test_analytics_only_for_owner(client, db_session):  # BR19
    _, course, _, (student,) = _setup(client, db_session)
    other = auth_header(client, email="nosy@test.edu")
    assert client.get(f"{API}/analytics/courses/{course['id']}", headers=other).status_code == 404
    assert client.get(f"{API}/analytics/courses/{course['id']}", headers=student).status_code == 403
