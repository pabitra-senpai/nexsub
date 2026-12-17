"""Regression tests for bugs found during review (all run without models/ffmpeg)."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

import nexsub.api as api
import nexsub.cli as cli
from nexsub.core.burn import escape_filter_path
from nexsub.core.formats import format_timestamp
from nexsub.core.models import Segment, Transcript
from nexsub.core.segmenter import SegmentationConfig, normalize_segments, split_segment
from nexsub.core.translate import translate_transcript
from nexsub.engines.base import Engine, TranscribeOptions


class UpperTranslator:
    def translate(self, text: str) -> str:
        return text.upper()


class EmptyTranslator:
    def translate(self, text: str) -> str:
        return ""


class BrokenTranslator:
    def translate(self, text: str) -> str:
        raise RuntimeError("network down")


def test_auto_language_is_normalised_in_api():
    assert TranscribeOptions(language="AUTO").language is None
    assert TranscribeOptions(language=" auto ").language is None
    assert TranscribeOptions(language="bn").language == "bn"


def test_translation_keeps_cue_ids():
    transcript = Transcript([Segment(0, 1, "hello", id=7)], language="en")
    result = translate_transcript(transcript, "bn", translator=UpperTranslator())
    assert [segment.id for segment in result] == [7]


def test_empty_translation_is_counted_as_failure():
    transcript = Transcript([Segment(0, 1, "hello")], language="en")
    with pytest.raises(RuntimeError, match="every cue"):
        translate_transcript(transcript, "bn", translator=EmptyTranslator(), retries=0)


def test_all_non_empty_cues_failing_still_raises_with_empty_cue_present():
    transcript = Transcript(
        [Segment(0, 1, ""), Segment(1, 2, "hello")], language="en"
    )
    with pytest.raises(RuntimeError, match="every cue"):
        translate_transcript(transcript, "bn", translator=BrokenTranslator(), retries=0)


def test_shifted_preserves_duration():
    shifted = Segment(2.0, 3.0, "hello").shifted(-2.5)
    assert (shifted.start, shifted.end) == (0.0, 1.0)
    assert shifted.duration == pytest.approx(1.0)


def test_short_cue_over_a_long_pause_keeps_its_full_span():
    # A 12 s raw segment containing one word used to be clipped to 7 s,
    # leaving 7–12 s of audio without subtitles.
    result = normalize_segments([Segment(0.0, 12.0, "Hello.")], SegmentationConfig())
    assert [(segment.start, segment.end, segment.text) for segment in result] == [
        (0.0, 12.0, "Hello.")
    ]


def test_max_duration_groups_without_truncating_the_timeline():
    result = normalize_segments(
        [Segment(0.0, 60.0, "hello world")],
        SegmentationConfig(max_duration=2.0, merge=False),
    )
    assert [segment.text for segment in result] == ["hello", "world"]
    # A single word cannot be split further, so its real span is kept rather
    # than truncating the audio coverage.
    assert result[0].start == 0.0
    assert result[-1].end == pytest.approx(60.0)
    for previous, current in zip(result, result[1:], strict=False):
        assert current.start == pytest.approx(previous.end)


def test_char_limit_splits_with_contiguous_timing():
    result = normalize_segments(
        [Segment(0.0, 40.0, "one two three four five six seven eight nine ten")],
        SegmentationConfig(max_chars=20, max_duration=7.0, merge=False),
    )
    assert len(result) > 1
    assert all(len(segment.text) <= 20 for segment in result)
    assert all(segment.duration <= 7.0 for segment in result)
    assert result[0].start == 0.0
    assert result[-1].end == pytest.approx(40.0)
    for previous, current in zip(result, result[1:], strict=False):
        assert current.start == pytest.approx(previous.end)


def test_word_level_split_respects_char_limit_and_coverage():
    result = split_segment(Segment(0.0, 60.0, "one two three four"), 10, 15)
    assert all(len(segment.text) <= 10 for segment in result)
    assert result[0].start == 0.0
    assert result[-1].end == pytest.approx(60.0)
    for previous, current in zip(result, result[1:], strict=False):
        assert current.start == pytest.approx(previous.end)


def test_timestamp_rounds_half_up():
    assert format_timestamp(0.0005) == "00:00:00,001"
    assert format_timestamp(1.5) == "00:00:01,500"


def test_escape_filter_path_handles_apostrophes():
    assert escape_filter_path("it's.srt") == "'it'\\''s.srt'"


def test_cli_reports_invalid_segmentation_options_cleanly(tmp_path: Path, capsys):
    media = tmp_path / "talk.mp4"
    media.write_bytes(b"")
    assert cli.main(["transcribe", str(media), "--max-chars", "0"]) == 1
    assert "max_chars" in capsys.readouterr().err


def test_cli_honours_output_dir_environment_variable(tmp_path: Path, monkeypatch):
    media = tmp_path / "talk.mp4"
    media.write_bytes(b"")
    target = tmp_path / "envout"
    monkeypatch.setenv("NEXSUB_OUTPUT_DIR", str(target))
    captured: dict = {}

    def fake_generate(source, **kwargs):
        captured.update(kwargs)
        return api.GenerationResult(Transcript())

    monkeypatch.setattr(cli, "generate", fake_generate)
    assert cli.main(["transcribe", str(media)]) == 0
    assert captured["output_dir"] == target


def test_info_reports_invalid_runtime_cleanly(monkeypatch, capsys):
    monkeypatch.setenv("NEXSUB_RUNTIME", "toaster")
    assert cli.main(["info"]) == 1
    assert "error:" in capsys.readouterr().err


def test_burn_can_be_repeated(tmp_path: Path, monkeypatch):
    media = tmp_path / "talk.mp4"
    media.write_bytes(b"")
    monkeypatch.setattr(
        api,
        "transcribe",
        lambda *args, **kwargs: Transcript([Segment(0, 1, "hi")]),
    )
    seen: list[dict] = []

    def fake_burn(video, subtitles, output, **kwargs):
        seen.append(kwargs)
        output.write_bytes(b"video")
        return output

    monkeypatch.setattr(api, "burn_subtitles", fake_burn)
    for _ in range(2):
        api.generate(media, output_dir=tmp_path / "subs", burn=True)
    assert len(seen) == 2
    assert all(call["overwrite"] is True for call in seen)


def test_generate_progress_never_moves_backwards_with_translation(tmp_path: Path, monkeypatch):
    media = tmp_path / "talk.mp4"
    media.write_bytes(b"")
    fractions: list[float] = []

    def fake_transcribe(source, **kwargs):
        on_progress = kwargs["on_progress"]
        on_progress(0.5, "half")
        on_progress(1.0, "done transcribing")
        return Transcript(
            [Segment(0.0, 1.0, "hello"), Segment(1.0, 2.0, "world")],
            language="en",
            duration=2.0,
        )

    def fake_translate(transcript, target, *, source=None, on_progress=None):
        for index in range(1, len(transcript) + 1):
            on_progress(index / len(transcript), f"cue {index}")
        return transcript

    monkeypatch.setattr(api, "transcribe", fake_transcribe)
    monkeypatch.setattr(api, "translate_transcript", fake_translate)
    api.generate(
        media,
        output_dir=tmp_path / "subs",
        translate_to="bn",
        on_progress=lambda fraction, message: fractions.append(fraction),
    )
    assert fractions == [
        pytest.approx(0.4),
        pytest.approx(0.8),
        pytest.approx(0.9),
        pytest.approx(1.0),
    ]
    assert fractions == sorted(fractions)


def test_injected_engine_ignores_model_options_with_a_warning(tmp_path: Path, caplog):
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"")

    class FakeEngine(Engine):
        name = "fake-warning"

        def transcribe(self, media, options=None, on_progress=None):
            return Transcript([Segment(0.0, 1.0, "hi")], language="en", duration=1.0)

    with caplog.at_level(logging.WARNING, logger="nexsub.api"):
        api.transcribe(media, engine=FakeEngine(), model="medium")
    assert "ignored" in caplog.text

    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="nexsub.api"):
        api.transcribe(media, engine=FakeEngine())
    assert caplog.text == ""


def test_translated_outputs_use_a_language_suffix(tmp_path: Path, monkeypatch):
    media = tmp_path / "talk.mp4"
    media.write_bytes(b"")
    monkeypatch.setattr(
        api,
        "transcribe",
        lambda *args, **kwargs: Transcript([Segment(0, 1, "hi")], language="en", duration=1.0),
    )
    monkeypatch.setattr(
        api,
        "translate_transcript",
        lambda transcript, target, **kwargs: transcript,
    )

    result = api.generate(
        media,
        output_dir=tmp_path / "subs",
        formats="srt,vtt",
        translate_to="BN",
    )

    assert {path.name for path in result.files.values()} == {"talk.bn.srt", "talk.bn.vtt"}


def test_language_suffix_is_sanitised(tmp_path: Path, monkeypatch):
    media = tmp_path / "talk.mp4"
    media.write_bytes(b"")
    monkeypatch.setattr(
        api,
        "transcribe",
        lambda *args, **kwargs: Transcript([Segment(0, 1, "hi")], language="en", duration=1.0),
    )
    monkeypatch.setattr(
        api,
        "translate_transcript",
        lambda transcript, target, **kwargs: transcript,
    )

    result = api.generate(
        media,
        output_dir=tmp_path / "subs",
        translate_to="../zh CN",
    )

    assert result.files["srt"].name == "talk.zh-cn.srt"
    assert result.files["srt"].parent == tmp_path / "subs"
