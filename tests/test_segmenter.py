"""Tests for cue splitting, merging, and timing normalisation."""

from __future__ import annotations

import pytest

from nexsub.core.models import Segment, Transcript
from nexsub.core.segmenter import (
    SegmentationConfig,
    normalize_segments,
    segment_transcript,
    split_segment,
    split_text,
)

LONG_TEXT = (
    "This is a fairly long transcription segment that should be divided into "
    "several readable subtitle cues without cutting any word in half."
)


def test_config_validation():
    with pytest.raises(ValueError):
        SegmentationConfig(max_chars=0)
    with pytest.raises(ValueError):
        SegmentationConfig(max_duration=0)
    with pytest.raises(ValueError):
        SegmentationConfig(max_gap=-1)


def test_split_text_short_and_empty():
    assert split_text("Hello world", 84) == ["Hello world"]
    assert split_text("   ", 84) == []


def test_split_text_respects_limit_and_words():
    chunks = split_text(LONG_TEXT, 30)
    assert len(chunks) > 1
    assert all(len(chunk) <= 30 for chunk in chunks)
    assert " ".join(chunks).split() == LONG_TEXT.split()


def test_split_text_hard_splits_single_long_word():
    chunks = split_text("abcdefghij", 4)
    assert chunks == ["abcd", "efgh", "ij"]


def test_split_segment_distributes_timing():
    segment = Segment(10.0, 20.0, LONG_TEXT)
    pieces = split_segment(segment, 40)
    assert len(pieces) > 1
    assert pieces[0].start == pytest.approx(10.0)
    assert pieces[-1].end == pytest.approx(20.0)
    for previous, current in zip(pieces, pieces[1:], strict=False):
        assert previous.end == pytest.approx(current.start)
        assert current.start >= previous.start
    assert " ".join(piece.text for piece in pieces).split() == LONG_TEXT.split()
    assert all(piece.duration > 0 for piece in pieces)


def test_normalize_merges_close_short_cues():
    segments = [Segment(0.0, 1.0, "Hello"), Segment(1.2, 2.0, "world")]
    result = normalize_segments(segments, SegmentationConfig(max_chars=84, max_gap=0.5))
    assert len(result) == 1
    assert result[0].text == "Hello world"
    assert result[0].start == 0.0
    assert result[0].end == 2.0
    assert result[0].id == 1


def test_normalize_does_not_merge_across_large_gap():
    segments = [Segment(0.0, 1.0, "Hello"), Segment(3.0, 4.0, "world")]
    result = normalize_segments(segments, SegmentationConfig(max_gap=0.5))
    assert [segment.text for segment in result] == ["Hello", "world"]


def test_normalize_respects_character_limit():
    segments = [Segment(0.0, 1.0, "a" * 50), Segment(1.1, 2.0, "b" * 50)]
    result = normalize_segments(segments, SegmentationConfig(max_chars=60, max_gap=1.0))
    assert len(result) == 2
    assert all(len(segment.text) <= 60 for segment in result)


def test_normalize_sorts_drops_empty_and_repairs_overlap():
    segments = [
        Segment(2.0, 3.0, "second"),
        Segment(0.0, 5.0, "first"),
        Segment(5.5, 6.0, "   "),
        Segment(6.0, 7.0, "third"),
    ]
    result = normalize_segments(segments, SegmentationConfig(merge=False))
    assert [segment.text for segment in result] == ["first", "second", "third"]
    assert [segment.id for segment in result] == [1, 2, 3]
    for previous, current in zip(result, result[1:], strict=False):
        assert current.start >= previous.end


def test_normalize_splits_long_cue_and_keeps_order():
    result = normalize_segments([Segment(0.0, 8.0, LONG_TEXT)], SegmentationConfig(max_chars=50))
    assert len(result) > 1
    assert [segment.id for segment in result] == list(range(1, len(result) + 1))
    assert all(len(segment.text) <= 50 for segment in result)
    assert result[-1].end == pytest.approx(8.0)


def test_segment_transcript_preserves_metadata():
    original = Transcript(
        segments=[Segment(0.0, 1.0, "hello"), Segment(1.1, 2.0, "world")],
        language="en",
        language_probability=0.9,
        duration=2.0,
        source="clip.mp4",
        metadata={"model": "tiny"},
    )
    result = segment_transcript(original)
    assert result.language == "en"
    assert result.duration == 2.0
    assert result.source == "clip.mp4"
    assert result.metadata == {"model": "tiny"}
    assert len(result) == 1
