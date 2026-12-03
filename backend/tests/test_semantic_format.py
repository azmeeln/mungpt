"""Formatting tests for generated answers."""
from app.algorithms.semantic_rag.engine import _tidy_lists


def test_single_line_bullets_are_split():
    text = "Causes include: - Cystitis [1]. - Bladder cancer [2]. - Stones [3]."
    assert _tidy_lists(text) == "Causes include:\n- Cystitis [1].\n- Bladder cancer [2].\n- Stones [3]."


def test_bullet_glyph_is_normalised():
    assert _tidy_lists("Options: • first • second") == "Options:\n- first\n- second"


def test_existing_newlines_are_preserved():
    text = "- Cystitis [1]\n- Stones [2]"
    assert _tidy_lists(text) == text


def test_excess_blank_lines_are_collapsed():
    assert _tidy_lists("One.\n\n\n\nTwo.") == "One.\n\nTwo."


def test_prose_without_bullets_is_untouched():
    text = "Bladder pain has several causes. A doctor can determine which applies."
    assert _tidy_lists(text) == text
