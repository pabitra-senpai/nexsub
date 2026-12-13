"""Unit tests for ffmpeg filter construction (ffmpeg itself is not required)."""

from __future__ import annotations

from nexsub.core.burn import (
    build_subtitles_filter,
    escape_filter_path,
    ffmpeg_available,
)


def test_escape_filter_path_quotes_and_escapes_colons():
    assert escape_filter_path("/tmp/my:subs.srt") == "'/tmp/my\\:subs.srt'"


def test_escape_filter_path_normalises_windows_separators():
    assert escape_filter_path(r"C:\media\subs.srt") == "'C\\:/media/subs.srt'"


def test_build_subtitles_filter_with_style():
    expression = build_subtitles_filter(
        "captions.srt", font_size=24, font_name="DejaVu Sans", outline=1.5, margin_v=30
    )
    assert expression.startswith("subtitles='captions.srt':force_style='")
    assert "FontSize=24" in expression
    assert "FontName=DejaVu Sans" in expression
    assert "Outline=1.5" in expression
    assert "MarginV=30" in expression


def test_ffmpeg_availability_is_boolean():
    assert isinstance(ffmpeg_available(), bool)
