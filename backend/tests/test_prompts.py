"""Unit tests for Q&A prompt assembly — slide context injection (FR-73..FR-78)."""
from __future__ import annotations

from app.infrastructure.ai import prompts


def test_slide_context_includes_title_bullets_and_script():
    out = prompts.slide_context(
        "Agile Process Models",
        ["Iterative cycles", "Adaptive planning"],
        "Today we look at how agile teams work in short cycles.",
        index=1,
    )
    assert "Current slide (#2)" in out  # index is 0-based, shown 1-based
    assert "Agile Process Models" in out
    assert "- Iterative cycles" in out
    assert "- Adaptive planning" in out
    assert "short cycles" in out


def test_slide_context_empty_when_nothing_to_ground():
    assert prompts.slide_context("", [], "") == ""
    assert prompts.slide_context("   ", [" "], "  ") == ""


def test_slide_context_omits_missing_parts():
    out = prompts.slide_context("Only A Title", [], "")
    assert "Title: Only A Title" in out
    assert "Points:" not in out
    assert "Narration:" not in out


def test_qa_user_embeds_slide_block_before_excerpts():
    slide = prompts.slide_context("The Slide", ["point"], "narration", index=0)
    out = prompts.qa_user("What does this mean?", [("Ch · 1", "some material")], slide)
    # slide context comes first so the model reads the student's immediate context
    assert out.index("Current slide") < out.index("Course material excerpts")
    assert "The Slide" in out
    assert "some material" in out
    assert "What does this mean?" in out


def test_qa_user_without_slide_is_still_valid():
    out = prompts.qa_user("A question", [("Ch · 1", "material")], "")
    assert "Current slide" not in out
    assert "Course material excerpts" in out
    assert "A question" in out
