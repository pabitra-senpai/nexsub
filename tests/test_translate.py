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


class BatchTranslator:
    def __init__(self) -> None:
        self.calls = 0
        self.batch_sizes: list[int] = []

    def translate(self, text: str) -> str:
        self.calls += 1
        return text.upper()

    def translate_batch(self, texts: list[str]) -> list[str]:
        self.batch_sizes.append(len(texts))
        return [text.upper() for text in texts]


class PartialBatchTranslator(BatchTranslator):
    def translate_batch(self, texts: list[str]) -> list[str]:
        self.batch_sizes.append(len(texts))
        return ["" if text == "bad" else text.upper() for text in texts]


class BrokenBatchTranslator(BatchTranslator):
    def translate_batch(self, texts: list[str]) -> list[str]:
        self.batch_sizes.append(len(texts))
        raise RuntimeError("429 Too Many Requests")


class BrokenBatchOnlyTranslator(BrokenBatchTranslator):
    def translate(self, text: str) -> str:
        self.calls += 1
        raise RuntimeError("network down")


def _cues(count: int) -> Transcript:
    return Transcript(
        segments=[Segment(index, index + 1, f"cue {index}") for index in range(count)],
        language="en",
    )


def test_batches_are_used_when_the_translator_supports_them():
    translator = BatchTranslator()
    result = translate_transcript(_cues(25), "bn", translator=translator, batch_size=10)
    assert translator.batch_sizes == [10, 10, 5]
    assert translator.calls == 0
    assert [segment.text for segment in result] == [f"CUE {index}" for index in range(25)]


def test_blank_batch_result_is_retried_per_cue():
    translator = PartialBatchTranslator()
    transcript = Transcript(
        segments=[Segment(0, 1, "bad"), Segment(1, 2, "good")], language="en"
    )
    result = translate_transcript(transcript, "bn", translator=translator)
    assert [segment.text for segment in result] == ["BAD", "GOOD"]
    assert translator.batch_sizes == [2]
    assert translator.calls == 1


def test_failed_batch_falls_back_to_per_cue_translation():
    translator = BrokenBatchTranslator()
    result = translate_transcript(_cues(2), "bn", translator=translator, retries=0)
    assert [segment.text for segment in result] == ["CUE 0", "CUE 1"]
    assert translator.batch_sizes == [2]
    assert translator.calls == 2


def test_every_cue_failing_still_raises_with_batching():
    translator = BrokenBatchOnlyTranslator()
    with pytest.raises(RuntimeError, match="every cue"):
        translate_transcript(_cues(2), "bn", translator=translator, retries=0)
    assert translator.batch_sizes == [2]
