"""High-level Python API.

Typical use::

    import nexsub

    transcript = nexsub.transcribe("talk.mp4", model="small")
    print(transcript.language, len(transcript))
    nexsub.write(transcript, "talk.srt")

Or run the whole pipeline (transcribe, optionally translate, write, burn)::

    result = nexsub.generate("talk.mp4", formats=["srt", "vtt"])
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from . import env
from .core.burn import burn_subtitles
from .core.formats import normalise_format, write
from .core.models import Segment, Transcript
from .core.segmenter import SegmentationConfig
from .core.transcribe import transcribe_media
from .core.translate import translate_transcript
from .engines.base import Engine, ProgressCallback, TranscribeOptions

logger = logging.getLogger(__name__)


@dataclass
class GenerationResult:
    """Everything produced by :func:`generate`."""

    transcript: Transcript
    files: dict[str, Path] = field(default_factory=dict)
    burned_video: Path | None = None


def transcribe(
    media: str | Path,
    *,
    model: str = "small",
    language: str | None = None,
    task: str = "transcribe",
    device: str = "auto",
    compute_type: str = "auto",
    beam_size: int = 5,
    vad_filter: bool = True,
    initial_prompt: str | None = None,
    engine: str | Engine = "faster-whisper",
    segmentation: SegmentationConfig | None = None,
    on_progress: ProgressCallback | None = None,
    on_segment: Callable[[Segment], None] | None = None,
    engine_options: dict | None = None,
) -> Transcript:
    """Transcribe a media file and return normalised cues.

    ``device="auto"`` (the default) uses CUDA when available and otherwise
    falls back to CPU with int8, logging a clear warning.

    When ``engine`` is an :class:`~nexsub.engines.base.Engine` instance, the
    caller owns it and is responsible for its configuration: ``model``,
    ``device``, ``compute_type`` and ``engine_options`` only apply when
    ``engine`` is a name (``"faster-whisper"`` by default).
    """
    if isinstance(engine, Engine) and (
        engine_options or model != "small" or device != "auto" or compute_type != "auto"
    ):
        logger.warning(
            "model/device/compute_type/engine_options are ignored because an Engine "
            "instance was passed; configure the engine itself instead."
        )

    options = TranscribeOptions(
        language=language,
        task=task,
        beam_size=beam_size,
        vad_filter=vad_filter,
        initial_prompt=initial_prompt,
        on_segment=on_segment,
    )
    options_for_engine = {
        "model_size": model,
        "device": device,
        "compute_type": compute_type,
    }
    options_for_engine.update(engine_options or {})
    return transcribe_media(
        media,
        engine=engine,
        options=options,
        segmentation=segmentation,
        engine_options=options_for_engine,
        on_progress=on_progress,
    )


def _language_tag(target: str) -> str:
    """Filesystem-safe tag for a language code (``bn``, ``zh-cn``, ...)."""
    return re.sub(r"[^a-z0-9]+", "-", str(target).strip().lower()).strip("-")


def _normalise_formats(formats: str | Iterable[str]) -> list[str]:
    if isinstance(formats, str):
        items = [item.strip() for item in formats.split(",")]
    else:
        items = [str(item).strip() for item in formats]
    normalised: list[str] = []
    for item in items:
        if not item:
            continue
        fmt = normalise_format(item)
        if fmt not in normalised:
            normalised.append(fmt)
    if not normalised:
        raise ValueError("At least one output format is required.")
    return normalised


def generate(
    media: str | Path,
    *,
    output_dir: str | Path | None = None,
    formats: str | Iterable[str] = ("srt",),
    translate_to: str | None = None,
    burn: bool = False,
    burn_options: dict | None = None,
    model: str = "small",
    language: str | None = None,
    task: str = "transcribe",
    device: str = "auto",
    compute_type: str = "auto",
    beam_size: int = 5,
    vad_filter: bool = True,
    initial_prompt: str | None = None,
    segmentation: SegmentationConfig | None = None,
    engine: str | Engine = "faster-whisper",
    engine_options: dict | None = None,
    on_progress: ProgressCallback | None = None,
    on_segment: Callable[[Segment], None] | None = None,
) -> GenerationResult:
    """Run transcription, optional translation, subtitle files, and burn-in.

    ``on_progress`` receives fractions across the whole pipeline: transcription
    covers 0–0.8 when translation follows (0–1 otherwise) and translation
    covers the rest, so progress never jumps backwards between stages.
    """
    requested = _normalise_formats(formats)
    if burn and "srt" not in requested:
        requested.append("srt")

    def stage_progress(start: float, end: float) -> ProgressCallback | None:
        if on_progress is None:
            return None

        def report(fraction: float, message: str) -> None:
            clamped = min(max(float(fraction), 0.0), 1.0)
            on_progress(start + (end - start) * clamped, message)

        return report

    translate_start = 0.8 if translate_to else 1.0
    transcript = transcribe(
        media,
        model=model,
        language=language,
        task=task,
        device=device,
        compute_type=compute_type,
        beam_size=beam_size,
        vad_filter=vad_filter,
        initial_prompt=initial_prompt,
        engine=engine,
        segmentation=segmentation,
        on_progress=stage_progress(0.0, translate_start),
        on_segment=on_segment,
        engine_options=engine_options,
    )

    if translate_to:
        transcript = translate_transcript(
            transcript,
            translate_to,
            source=transcript.language,
            on_progress=stage_progress(translate_start, 1.0),
        )

    media_path = Path(media).expanduser()
    target_dir = Path(output_dir).expanduser() if output_dir else env.default_output_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    # A translated run gets a language suffix (talk.bn.srt) so it never
    # overwrites the subtitles in the language that was spoken.
    stem = media_path.stem
    if translate_to:
        tag = _language_tag(translate_to)
        if tag:
            stem = f"{stem}.{tag}"

    files: dict[str, Path] = {}
    for fmt in requested:
        files[fmt] = write(transcript, target_dir / f"{stem}.{fmt}", fmt)

    burned: Path | None = None
    if burn:
        suffix = media_path.suffix or ".mp4"
        burn_args = dict(burn_options or {})
        # Subtitle files are overwritten on re-runs; the burned video should
        # behave the same way so an identical command can be repeated.
        burn_args.setdefault("overwrite", True)
        burned = burn_subtitles(
            media_path,
            files["srt"],
            target_dir / f"{stem}.burned{suffix}",
            **burn_args,
        )

    return GenerationResult(transcript=transcript, files=files, burned_video=burned)
