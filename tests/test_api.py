"""End-to-end API test with a fake engine, so no model is downloaded."""

from __future__ import annotations

from pathlib import Path

import nexsub
from nexsub.core.models import Segment, Transcript
from nexsub.engines.base import Engine, TranscribeOptions


class FakeEngine(Engine):
    name = "fake"

    def __init__(self) -> None:
        self.calls = 0
        self.closed = False

    def transcribe(self, media, options=None, on_progress=None):
        self.calls += 1
        assert isinstance(options, TranscribeOptions)
        if on_progress is not None:
            on_progress(0.5, "halfway")
        return Transcript(
            segments=[Segment(0.0, 1.0, "Hello"), Segment(1.1, 2.0, "world")],
            language="en",
            duration=2.0,
            source=str(media),
        )

    def close(self) -> None:
        self.closed = True


def test_transcribe_with_injected_engine(tmp_path: Path):
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"")
    engine = FakeEngine()
    progress: list[float] = []
    result = nexsub.transcribe(
        media, engine=engine, on_progress=lambda fraction, _: progress.append(fraction)
    )
    assert engine.calls == 1
    assert engine.closed is False  # caller owns injected engines
    assert progress == [0.5]
    assert result.language == "en"
    assert len(result) == 1
    assert result.segments[0].text == "Hello world"


def test_generate_writes_requested_formats(tmp_path: Path):
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"")
    out = tmp_path / "subs"
    result = nexsub.generate(
        media,
        engine=FakeEngine(),
        output_dir=out,
        formats="srt,json",
    )
    assert set(result.files) == {"srt", "json"}
    assert (
        result.files["srt"]
        .read_text(encoding="utf-8")
        .startswith("1\n00:00:00,000 --> 00:00:02,000\n")
    )
    assert '"language": "en"' in result.files["json"].read_text(encoding="utf-8")
    assert result.burned_video is None
    assert result.transcript.metadata == {}


def test_missing_media_is_reported(tmp_path: Path):
    try:
        nexsub.transcribe(tmp_path / "missing.mp4", engine=FakeEngine())
    except FileNotFoundError as exc:
        assert "missing.mp4" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected FileNotFoundError")


def test_on_segment_hook_is_forwarded(tmp_path: Path):
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"")
    seen: list[Segment] = []

    class HookEngine(FakeEngine):
        name = "hook-fake"

        def transcribe(self, media, options=None, on_progress=None):
            if options is not None and options.on_segment is not None:
                options.on_segment(Segment(0.0, 1.0, "live"))
            return Transcript([Segment(0.0, 1.0, "live")], language="en", duration=1.0)

    nexsub.transcribe(media, engine=HookEngine(), on_segment=seen.append)
    assert [segment.text for segment in seen] == ["live"]
