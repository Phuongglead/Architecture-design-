"""KeywordRetriever (UC19 step 4): ranking is grounded in the chapter's chunks."""
from __future__ import annotations

from app.core.security import hash_password
from app.domain import Chapter, Course, DocumentChunk, User
from app.infrastructure.ai.retriever import KeywordRetriever

retriever = KeywordRetriever()


def _chapter(db, code: str) -> Chapter:
    teacher = User(name="T", email=f"{code}@test.edu", password_hash=hash_password("Passw0rd"), role="teacher")
    db.add(teacher)
    db.flush()
    course = Course(owner_id=teacher.id, name="C", join_code=code)
    db.add(course)
    chapter = course.add_chapter("Ch")
    db.flush()
    return chapter


def _seed_chunks(db) -> int:
    chapter = _chapter(db, "RAGRAG")
    contents = [
        ("Ch · Slide 1", "The software crisis was named at the 1968 NATO conference when projects ran late and over budget."),
        ("Ch · Slide 2", "Agile is an iterative and adaptive process model with short repeating cycles."),
        ("Ch · Slide 3", "Maintenance is the longest and most expensive phase of the software lifecycle."),
    ]
    for i, (label, text) in enumerate(contents):
        db.add(DocumentChunk(chapter_id=chapter.id, chunk_index=i, content=text, source_label=label))
    db.commit()
    return chapter.id


def test_retrieve_ranks_relevant_chunk_first(db_session):
    chapter_id = _seed_chunks(db_session)
    results = retriever.retrieve(db_session, chapter_id, "Tell me about agile process models", k=2)
    assert results and "Agile" in results[0][1]


def test_retrieve_empty_chapter_returns_nothing(db_session):
    chapter = _chapter(db_session, "RAG222")
    db_session.commit()
    assert retriever.retrieve(db_session, chapter.id, "anything", k=4) == []


def test_retrieve_crisis_question(db_session):
    chapter_id = _seed_chunks(db_session)
    results = retriever.retrieve(db_session, chapter_id, "When was the software crisis named?", k=1)
    assert results and "crisis" in results[0][1].lower()
