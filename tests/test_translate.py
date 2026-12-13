"""Translation keeps cue timing and degrades gracefully."""

from __future__ import annotations

import pytest

from nexsub.core.models import Segment, Transcript
from nexsub.core.translate import translate_transcript


class UpperTranslator:
    def translate(self, text: str) -> str:
        return text.upper()


class BrokenTranslator:
    def __init__(self) -> None:
        self.calls = 0

    def translate(self, text: str) -> str:
        self.calls += 1
        raise RuntimeError("network down")


class FlakyTranslator:
    def __init__(self) -> None:
        self.calls = 0

    def translate(self, text: str) -> str:
        self.calls += 1
        if text == "bad":
            raise RuntimeError("network down")
        return text.upper()


def test_translation_preserves_timing_and_updates_metadata():
    transcript = Transcript(
        segments=[Segment(1.0, 2.0, "hello"), Segment(2.5, 4.0, "world")],
        language="en",
        duration=4.0,
    )
    result = translate_transcript(transcript, "bn", translator=UpperTranslator())
    assert [segment.text for segment in result] == ["HELLO", "WORLD"]
    assert [segment.start for segment in result] == [1.0, 2.5]
    assert [segment.end for segment in result] == [2.0, 4.0]
    assert result.language == "bn"
    assert result.metadata["translated_to"] == "bn"
    assert result.metadata["translated_from"] == "en"


def test_empty_target_is_rejected():
    with pytest.raises(ValueError, match="target language"):
        translate_transcript(Transcript(), "", translator=UpperTranslator())


def test_failed_cues_keep_original_text():
    transcript = Transcript(segments=[Segment(0, 1, "bad"), Segment(1, 2, "good")], language="en")
    flaky = FlakyTranslator()
    result = translate_transcript(transcript, "bn", translator=flaky, retries=1)
    assert result.segments[0].text == "bad"
    assert result.segments[1].text == "GOOD"
    assert flaky.calls == 3  # two attempts for the failing cue, one for the good cue


def test_all_failures_raise():
    transcript = Transcript(segments=[Segment(0, 1, "one"), Segment(1, 2, "two")], language="en")
    broken = BrokenTranslator()
    with pytest.raises(RuntimeError, match="every cue"):
        translate_transcript(transcript, "bn", translator=broken, retries=0)
    assert broken.calls == 2
