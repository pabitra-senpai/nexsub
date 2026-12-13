"""Transcription orchestration: engine -> segmentation -> transcript."""

from __future__ import annotations

from pathlib import Path

from ..engines.base import (
    Engine,
    ProgressCallback,
    TranscribeOptions,
    create_engine,
)
from .models import Transcript
from .segmenter import SegmentationConfig, segment_transcript


class Transcriber:
    """Reusable transcription session that owns an engine."""

    def __init__(self, engine: Engine, segmentation: SegmentationConfig | None = None) -> None:
        self.engine = engine
        self.segmentation = segmentation or SegmentationConfig()

    def __enter__(self) -> Transcriber:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        self.engine.close()

    def transcribe(
        self,
        media: str | Path,
        options: TranscribeOptions | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> Transcript:
        path = Path(media).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"Media file not found: {path}")
        transcript = self.engine.transcribe(path, options, on_progress=on_progress)
        return segment_transcript(transcript, self.segmentation)


def transcribe_media(
    media: str | Path,
    *,
    engine: str | Engine = "faster-whisper",
    options: TranscribeOptions | None = None,
    segmentation: SegmentationConfig | None = None,
    engine_options: dict | None = None,
    on_progress: ProgressCallback | None = None,
) -> Transcript:
    """Transcribe ``media`` with a named or pre-built engine.

    When ``engine`` is a name it is created here (and closed afterwards); when
    it is an :class:`Engine` instance the caller keeps ownership.
    """
    if isinstance(engine, Engine):
        return Transcriber(engine, segmentation).transcribe(media, options, on_progress=on_progress)

    instance = create_engine(engine, **(engine_options or {}))
    transcriber = Transcriber(instance, segmentation)
    try:
        return transcriber.transcribe(media, options, on_progress=on_progress)
    finally:
        transcriber.close()
