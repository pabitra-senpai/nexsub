"""Subtitle renderers: SRT, WebVTT, plain text, and JSON.

All functions take a :class:`~nexsub.core.models.Transcript` and return text,
except :func:`write`, which writes a file. Nothing here touches audio or
models, which makes the formats easy to test and reuse.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import Transcript

SUPPORTED_FORMATS: tuple[str, ...] = ("srt", "vtt", "txt", "json")


def format_timestamp(seconds: float, *, separator: str = ",") -> str:
    """Format seconds as ``HH:MM:SS,mmm`` (SRT) or ``HH:MM:SS.mmm`` (VTT)."""
    # Round half up (Python's round() is banker's rounding, which would turn
    # 0.0005 s into 0 ms instead of 1 ms).
    total_ms = int(max(0.0, float(seconds)) * 1000 + 0.5)
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1_000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{separator}{millis:03d}"


def wrap_text(text: str, line_length: int | None = 42) -> str:
    """Wrap a cue across lines without breaking words."""
    if not line_length or line_length <= 0:
        return text
    words = text.split()
    if not words:
        return ""
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= line_length:
            current = f"{current} {word}"
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return "\n".join(lines)


def to_srt(transcript: Transcript, *, line_length: int | None = 42) -> str:
    """Render a transcript as SubRip (``.srt``)."""
    cues: list[str] = []
    for index, segment in enumerate(transcript.segments, start=1):
        text = wrap_text(segment.text, line_length)
        cues.append(
            f"{index}\n"
            f"{format_timestamp(segment.start, separator=',')} --> "
            f"{format_timestamp(segment.end, separator=',')}\n"
            f"{text}"
        )
    return "\n\n".join(cues) + ("\n" if cues else "")


def to_vtt(transcript: Transcript, *, line_length: int | None = 42) -> str:
    """Render a transcript as WebVTT (``.vtt``)."""
    cues: list[str] = []
    for index, segment in enumerate(transcript.segments, start=1):
        text = wrap_text(segment.text, line_length)
        cues.append(
            f"{index}\n"
            f"{format_timestamp(segment.start, separator='.')} --> "
            f"{format_timestamp(segment.end, separator='.')}\n"
            f"{text}"
        )
    body = "\n\n".join(cues)
    if not body:
        return "WEBVTT\n"
    return "WEBVTT\n\n" + body + "\n"


def to_txt(transcript: Transcript, *, timestamps: bool = False) -> str:
    """Render a transcript as plain text, optionally with cue timestamps."""
    if timestamps:
        lines = [
            f"[{format_timestamp(segment.start, separator='.')} --> "
            f"{format_timestamp(segment.end, separator='.')}] {segment.text}"
            for segment in transcript.segments
            if segment.text
        ]
    else:
        lines = [segment.text for segment in transcript.segments if segment.text]
    return "\n".join(lines) + ("\n" if lines else "")


def to_json(transcript: Transcript, *, indent: int = 2) -> str:
    """Render a transcript as JSON, including language metadata."""
    return json.dumps(transcript.to_dict(), ensure_ascii=False, indent=indent) + "\n"


def dumps(
    transcript: Transcript,
    fmt: str = "srt",
    *,
    line_length: int | None = 42,
    txt_timestamps: bool = False,
    indent: int = 2,
) -> str:
    """Render ``transcript`` in any supported format."""
    normalised = fmt.lower().lstrip(".")
    if normalised == "srt":
        return to_srt(transcript, line_length=line_length)
    if normalised == "vtt":
        return to_vtt(transcript, line_length=line_length)
    if normalised == "txt":
        return to_txt(transcript, timestamps=txt_timestamps)
    if normalised == "json":
        return to_json(transcript, indent=indent)
    raise ValueError(
        f"Unsupported subtitle format {fmt!r}; choose one of {', '.join(SUPPORTED_FORMATS)}."
    )


def normalise_format(fmt: str) -> str:
    """Validate and normalise a format name."""
    normalised = fmt.lower().lstrip(".")
    if normalised not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported subtitle format {fmt!r}; choose one of {', '.join(SUPPORTED_FORMATS)}."
        )
    return normalised


def write(
    transcript: Transcript,
    path: str | Path,
    fmt: str | None = None,
    **options: Any,
) -> Path:
    """Write ``transcript`` to ``path`` and return the resolved path.

    When ``fmt`` is omitted the format is inferred from the file extension.
    """
    target = Path(path).expanduser()
    if fmt is None:
        suffix = target.suffix.lower().lstrip(".")
        fmt = normalise_format(suffix or "srt")
    else:
        fmt = normalise_format(fmt)
    target.parent.mkdir(parents=True, exist_ok=True)
    content = dumps(transcript, fmt, **options)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    return target
