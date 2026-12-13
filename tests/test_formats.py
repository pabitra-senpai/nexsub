"""Tests for SRT, WebVTT, text, and JSON rendering."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from nexsub.core.formats import (
    format_timestamp,
    to_json,
    to_srt,
    to_txt,
    to_vtt,
    wrap_text,
    write,
)
from nexsub.core.models import Segment, Transcript


def sample() -> Transcript:
    return Transcript(
        segments=[
            Segment(0.0, 1.5, "Hello world", id=1),
            Segment(2.0, 4.25, "Second cue.", id=2),
        ],
        language="en",
        language_probability=0.98,
        duration=4.5,
        source="talk.mp4",
        metadata={"engine": "faster-whisper"},
    )


@pytest.mark.parametrize(
    ("seconds", "separator", "expected"),
    [
        (0, ",", "00:00:00,000"),
        (1.5, ",", "00:00:01,500"),
        (3661.234, ",", "01:01:01,234"),
        (1.5, ".", "00:00:01.500"),
        (-5, ",", "00:00:00,000"),
    ],
)
def test_format_timestamp(seconds, separator, expected):
    assert format_timestamp(seconds, separator=separator) == expected


def test_srt_exact_output():
    expected = (
        "1\n"
        "00:00:00,000 --> 00:00:01,500\n"
        "Hello world\n"
        "\n"
        "2\n"
        "00:00:02,000 --> 00:00:04,250\n"
        "Second cue.\n"
    )
    assert to_srt(sample()) == expected


def test_vtt_exact_output():
    expected = (
        "WEBVTT\n"
        "\n"
        "1\n"
        "00:00:00.000 --> 00:00:01.500\n"
        "Hello world\n"
        "\n"
        "2\n"
        "00:00:02.000 --> 00:00:04.250\n"
        "Second cue.\n"
    )
    assert to_vtt(sample()) == expected


def test_empty_transcripts_stay_valid():
    empty = Transcript()
    assert to_srt(empty) == ""
    assert to_vtt(empty) == "WEBVTT\n"
    assert to_txt(empty) == ""
    assert json.loads(to_json(empty))["segments"] == []


def test_txt_with_and_without_timestamps():
    assert to_txt(sample()) == "Hello world\nSecond cue.\n"
    assert (
        to_txt(sample(), timestamps=True) == "[00:00:00.000 --> 00:00:01.500] Hello world\n"
        "[00:00:02.000 --> 00:00:04.250] Second cue.\n"
    )


def test_json_roundtrip_preserves_metadata():
    data = json.loads(to_json(sample()))
    assert data["language"] == "en"
    assert data["language_probability"] == 0.98
    assert data["metadata"] == {"engine": "faster-whisper"}
    assert [item["text"] for item in data["segments"]] == ["Hello world", "Second cue."]

    restored = Transcript.from_dict(data)
    assert len(restored) == 2
    assert restored.language == "en"
    assert restored.text == "Hello world\nSecond cue."
    assert restored.segments[1].start == 2.0


def test_srt_wraps_long_lines_without_breaking_words():
    transcript = Transcript(
        segments=[Segment(0, 2, "one two three four five six seven eight nine ten")]
    )
    output = to_srt(transcript, line_length=20)
    cue_text = output.splitlines()[2:]
    assert all(len(line) <= 20 for line in cue_text)
    assert " ".join(cue_text).split() == transcript.segments[0].text.split()


def test_wrap_text_keeps_long_words_intact():
    assert wrap_text("short supercalifragilistic", 10) == "short\nsupercalifragilistic"


def test_unsupported_format_raises(tmp_path: Path):
    with pytest.raises(ValueError, match="Unsupported subtitle format"):
        write(sample(), tmp_path / "out.ass", "ass")


def test_write_infers_format_and_creates_directories(tmp_path: Path):
    target = write(sample(), tmp_path / "nested" / "talk.vtt")
    assert target.exists()
    assert target.read_text(encoding="utf-8").startswith("WEBVTT\n")
    assert target.read_text(encoding="utf-8").endswith("Second cue.\n")


def test_write_with_explicit_format(tmp_path: Path):
    target = write(sample(), tmp_path / "captions.txt", "txt")
    assert target.read_text(encoding="utf-8") == "Hello world\nSecond cue.\n"
