"""Unit tests of the domain layer — no database, no HTTP.

They pin the state machines (Course, Chapter, QuizAttempt, Job) and the
polymorphic grading of the Question hierarchy described in Chương 4.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from app.core.errors import BusinessRuleViolation, ConflictError, InvalidStateTransition
from app.domain import (
    AttemptStatus,
    Course,
    CourseNotReady,
    CourseStatus,
    EssayQuestion,
    FileUploadQuestion,
    Job,
    JobStatus,
    JobType,
    MultipleChoiceQuestion,
    Question,
    Quiz,
    ScriptStatus,
    Slide,
    StudentProgress,
    User,
)
from app.domain.events import AttemptAwaitingReview, AttemptGraded, CourseRevertedToDraft


def _course(n_chapters: int = 1) -> Course:
    course = Course(id=1, owner_id=10, name="C", join_code="ABC123", status=CourseStatus.DRAFT)
    for _ in range(n_chapters):
        ch = course.add_chapter("Ch")
        ch.slides.append(Slide(order_index=0, title="S", script="narration"))
    return course


# ---------------- Course / Chapter state machines ----------------
class TestCoursePublishing:
    def test_publish_requires_every_chapter_approved(self):  # BR04
        course = _course(2)
        course.chapters[0].approve()
        with pytest.raises(CourseNotReady) as e:
            course.publish()
        assert e.value.problems == ["Ch: script not approved"]
        assert course.status == CourseStatus.DRAFT

    def test_publish_succeeds_when_all_approved(self):
        course = _course(2)
        for ch in course.chapters:
            ch.approve()
        course.publish()
        assert course.is_published

    def test_publish_twice_is_rejected(self):
        course = _course()
        course.chapters[0].approve()
        course.publish()
        with pytest.raises(InvalidStateTransition):
            course.publish()

    def test_course_without_chapters_cannot_publish(self):
        with pytest.raises(CourseNotReady):
            Course(owner_id=1, name="Empty", join_code="X", status=CourseStatus.DRAFT).publish()

    def test_editing_a_published_course_reverts_it_to_draft(self):  # BR05 + BR08
        course = _course()
        ch = course.chapters[0]
        ch.approve()
        course.publish()
        ch.slides[0].edit_script("new words")
        assert ch.script_status == ScriptStatus.PENDING
        assert course.status == CourseStatus.DRAFT
        assert isinstance(course.pull_events()[0], CourseRevertedToDraft)
        assert course.pull_events() == []  # events are pulled once

    def test_adding_a_chapter_to_a_published_course_reverts_it(self):
        course = _course()
        course.chapters[0].approve()
        course.publish()
        course.add_chapter("New")
        assert course.status == CourseStatus.DRAFT

    def test_rename_locked_after_publish(self):  # BR06
        course = _course()
        course.chapters[0].approve()
        course.publish()
        with pytest.raises(InvalidStateTransition):
            course.rename("Other")

    def test_move_chapter_swaps_neighbours(self):
        course = _course(3)
        first, second, _ = course.ordered_chapters
        course.move_chapter(second, -1)
        assert course.ordered_chapters[:2] == [second, first]
        with pytest.raises(ConflictError):
            course.move_chapter(second, -1)  # already first


class TestChapterLifecycle:
    def test_approve_needs_scripted_slides(self):  # UC13 alt 2a
        course = Course(owner_id=1, name="C", join_code="X", status=CourseStatus.DRAFT)
        ch = course.add_chapter()
        with pytest.raises(InvalidStateTransition):
            ch.approve()
        ch.slides.append(Slide(order_index=0, title="S", script="  "))
        with pytest.raises(InvalidStateTransition):
            ch.approve()

    def test_generation_cycle(self):
        ch = _course().chapters[0]
        ch.start_generation()
        assert ch.script_status == ScriptStatus.PROCESSING
        with pytest.raises(InvalidStateTransition):
            ch.start_generation()  # no concurrent run
        with pytest.raises(InvalidStateTransition):
            ch.approve()  # UC13 alt 2b
        ch.fail_generation()
        assert ch.script_status == ScriptStatus.PENDING
        ch.start_generation()
        ch.complete_generation()
        assert ch.is_ready


# ---------------- polymorphic grading ----------------
class TestQuestionHierarchy:
    def test_factory_builds_the_right_subclass(self):
        assert isinstance(Question.create("mc", "q", ["a", "b"], 0), MultipleChoiceQuestion)
        assert isinstance(Question.create("text", "q"), EssayQuestion)
        assert isinstance(Question.create("file", "q"), FileUploadQuestion)
        with pytest.raises(BusinessRuleViolation):
            Question.create("rating", "q")

    def test_validation_rules(self):  # BR09
        with pytest.raises(BusinessRuleViolation):
            Question.create("mc", "q", ["only one"], 0).validate(1)
        with pytest.raises(BusinessRuleViolation):
            Question.create("mc", "q", ["a", "b"], 5).validate(1)
        with pytest.raises(BusinessRuleViolation):
            Question.create("text", "   ").validate(1)

    @pytest.mark.parametrize("response,expected", [(1, 1.0), ("1", 1.0), (0, 0.0), (None, 0.0), ("x", 0.0)])
    def test_multiple_choice_grades_itself(self, response, expected):
        assert Question.create("mc", "q", ["a", "b"], 1).grade(response).awarded == expected

    def test_essay_and_file_need_review_unless_empty(self):
        assert Question.create("text", "q").grade("an answer").needs_review
        assert Question.create("text", "q").grade("  ").awarded == 0.0
        assert Question.create("file", "q").grade("answers/s1/q1/x.pdf").needs_review
        assert Question.create("file", "q").grade(None).awarded == 0.0


class TestQuizAttempt:
    def _quiz(self) -> Quiz:
        course = _course()
        quiz = Quiz(title="Q")
        course.chapters[0].quizzes.append(quiz)
        for i, q in enumerate([Question.create("mc", "q1", ["a", "b"], 0), Question.create("text", "q2")]):
            quiz.add_question(q)
            q.id = i + 1
        return quiz

    def test_submit_with_essay_waits_for_review(self):
        quiz = self._quiz()
        attempt = quiz.submit(User(id=5, name="Stu"), {1: 0, 2: "because"})
        assert attempt.status == AttemptStatus.PENDING_REVIEW
        assert attempt.score is None and attempt.pending_review == 1
        assert isinstance(attempt.pull_events()[0], AttemptAwaitingReview)

    def test_manual_grading_completes_the_attempt(self):  # UC16, BR10, BR11
        quiz = self._quiz()
        attempt = quiz.submit(User(id=5, name="Stu"), {1: 0, 2: "because"})
        attempt.pull_events()
        with pytest.raises(InvalidStateTransition):
            attempt.complete_review()  # alt 6a: still ungraded
        with pytest.raises(BusinessRuleViolation):
            attempt.grade_manually(2, 0.7)  # not an allowed mark
        with pytest.raises(BusinessRuleViolation):
            attempt.grade_manually(1, 1.0)  # MC is auto-graded
        attempt.grade_manually(2, 0.5, "Partly right")
        attempt.complete_review()
        assert attempt.status == AttemptStatus.GRADED
        assert attempt.score == 75.0  # (1 + 0.5) / 2
        assert isinstance(attempt.pull_events()[0], AttemptGraded)
        with pytest.raises(InvalidStateTransition):
            attempt.grade_manually(2, 1.0)

    def test_all_auto_graded_is_final_immediately(self):
        quiz = self._quiz()
        attempt = quiz.submit(User(id=5, name="Stu"), {1: 1, 2: ""})
        assert attempt.status == AttemptStatus.GRADED and attempt.score == 0.0


# ---------------- other entities ----------------
def test_progress_never_decreases():  # BR16
    p = StudentProgress.start(1, 1)
    p.sync(3, [0, 1, 2, 3], 300, 80.0)
    p.sync(1, [0, 1], 100, 20.0, replayed_slide=1)
    assert p.completion_percentage == 80.0 and p.time_spent_seconds == 300
    assert p.slides_visited == [0, 1, 2, 3] and p.slide_replays == {"1": 1}


def test_streak_counts_consecutive_days():
    u = User(name="S", streak_days=0)
    u.record_learning_activity(date(2026, 1, 1))
    u.record_learning_activity(date(2026, 1, 1))
    u.record_learning_activity(date(2026, 1, 2))
    assert u.streak_days == 2
    u.record_learning_activity(date(2026, 1, 5))
    assert u.streak_days == 1


def test_password_policy():  # BR01
    User.check_password_policy("Passw0rd")
    for weak in ("short1A", "nouppercase1", "NoDigitsHere"):
        with pytest.raises(BusinessRuleViolation):
            User.check_password_policy(weak)


def test_reset_token_is_single_use_and_expires():  # BR13
    u = User(name="U")
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    u.issue_reset_token("h", timedelta(minutes=15), now=now)
    assert u.can_reset_with("h", now=now + timedelta(minutes=14))
    assert not u.can_reset_with("h", now=now + timedelta(minutes=16))
    assert not u.can_reset_with("other", now=now)
    u.change_password("new-hash")
    assert not u.can_reset_with("h", now=now)


def test_job_lifecycle():
    job = Job.queue(1, JobType.INGESTION)
    job.start()
    assert job.status == JobStatus.PROCESSING and job.attempts == 1
    job.schedule_retry("boom")
    assert job.status == JobStatus.QUEUED and job.can_retry(3)
    job.start()
    job.start()
    assert not job.can_retry(3)
    job.fail("boom")
    assert job.status == JobStatus.FAILED
