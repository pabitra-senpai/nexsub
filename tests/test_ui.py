"""Smoke tests for the optional Gradio UI.

Skipped when Gradio is not installed. CI runs this file with Gradio 5 and 6 so
version-specific constructor changes are caught.
"""

from __future__ import annotations

import warnings

import pytest

pytest.importorskip("gradio")

import gradio as gr  # noqa: E402

from nexsub import ui  # noqa: E402


def test_build_ui_smoke_without_deprecation_warning():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        demo = ui.build_ui()

    messages = [str(item.message) for item in caught]
    assert not any("moved from the Blocks constructor" in message for message in messages)
    assert demo is not None
    assert hasattr(demo, "_nexsub_theme")


def test_textbox_options_match_installed_gradio():
    # Gradio 6 replaced show_copy_button with buttons=["copy"].
    assert ui._supports(gr.Textbox, "show_copy_button") or ui._supports(gr.Textbox, "buttons")
