"""Turn raw ASR segments into readable subtitle cues.

Whisper segments are usually sentences, which are often too long for a
subtitle line and occasionally split mid-sentence. This module cleans up
timing, merges tiny fragments, and splits long cues at word boundaries while
distributing the original timing proportionally.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import Segment, Transcript


@dataclass(frozen=True)
class SegmentationConfig:
    """Limits applied when normalising a transcript.

    ``max_chars`` counts characters across the whole cue (not per rendered
    line). The default of 84 fits two 42-character subtitle lines.
    """

    max_chars: int = 84
    max_duration: float = 7.0
    min_duration: float = 0.5
    max_gap: float = 0.75
    merge: bool = True

    def __post_init__(self) -> None:
        if self.max_chars < 1:
            raise ValueError("max_chars must be at least 1")
        if self.max_duration <= 0:
            raise ValueError("max_duration must be greater than 0")
        if self.min_duration < 0:
            raise ValueError("min_duration cannot be negative")
        if self.max_gap < 0:
            raise ValueError("max_gap cannot be negative")


def _hard_split(word: str, max_chars: int) -> list[str]:
    return [word[index : index + max_chars] for index in range(0, len(word), max_chars)]


def split_text(text: str, max_chars: int = 84) -> list[str]:
    """Split text into chunks of at most ``max_chars`` without breaking words.

    A single word longer than ``max_chars`` is hard-split, which is the only
    case where a chunk can end mid-word.
    """
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1")
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    current = ""
    for word in words:
        if len(word) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            pieces = _hard_split(word, max_chars)
            chunks.extend(pieces[:-1])
            current = pieces[-1]
            continue
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= max_chars:
            current = f"{current} {word}"
        else:
            chunks.append(current)
            current = word
    if current:
        chunks.append(current)
    return chunks


def split_segment(segment: Segment, max_chars: int = 84) -> list[Segment]:
    """Split one long cue, distributing its duration by character count."""
    pieces = split_text(segment.text, max_chars)
    if len(pieces) <= 1:
        return [Segment(segment.start, segment.end, segment.text)]

    total_chars = sum(len(piece) for piece in pieces)
    output: list[Segment] = []
    elapsed_chars = 0
    for piece in pieces:
        start = segment.start + segment.duration * (elapsed_chars / total_chars)
        elapsed_chars += len(piece)
        end = segment.start + segment.duration * (elapsed_chars / total_chars)
        output.append(Segment(start, max(start, end), piece))
    # Guard against floating point drift at the tail.
    output[-1].end = segment.end
    return output


def merge_segments(segments: list[Segment], config: SegmentationConfig) -> list[Segment]:
    """Merge adjacent cues when they are short, close, and fit the limits."""
    if not config.merge or not segments:
        return list(segments)
    merged: list[Segment] = []
    for segment in segments:
        if not segment.text:
            continue
        if not merged:
            merged.append(segment)
            continue
        current = merged[-1]
        gap = segment.start - current.end
        combined_text = f"{current.text} {segment.text}"
        combined_duration = segment.end - current.start
        if (
            gap <= config.max_gap
            and len(combined_text) <= config.max_chars
            and combined_duration <= config.max_duration
        ):
            merged[-1] = Segment(current.start, segment.end, combined_text)
        else:
            merged.append(segment)
    return merged


def _repair_overlaps(segments: list[Segment], min_duration: float) -> list[Segment]:
    repaired: list[Segment] = []
    previous_end = 0.0
    for segment in segments:
        start = max(segment.start, previous_end)
        end = max(segment.end, start)
        if end - start <= 0 and min_duration > 0:
            end = start + min_duration
        repaired.append(Segment(start, end, segment.text))
        previous_end = end
    return repaired


def normalize_segments(
    segments: list[Segment] | tuple[Segment, ...],
    config: SegmentationConfig | None = None,
) -> list[Segment]:
    """Clean, sort, merge, split, and renumber cues."""
    config = config or SegmentationConfig()
    cleaned = [segment for segment in segments if segment.text.strip()]
    if not cleaned:
        return []

    cleaned.sort(key=lambda item: (item.start, item.end))
    cleaned = _repair_overlaps(cleaned, config.min_duration)
    merged = merge_segments(cleaned, config)

    split: list[Segment] = []
    for segment in merged:
        split.extend(split_segment(segment, config.max_chars))

    split = _repair_overlaps(split, config.min_duration)
    return [
        Segment(segment.start, segment.end, segment.text, id=index)
        for index, segment in enumerate(split, start=1)
    ]


def segment_transcript(
    transcript: Transcript, config: SegmentationConfig | None = None
) -> Transcript:
    """Return a copy of ``transcript`` with normalised cues."""
    segments = normalize_segments(transcript.segments, config)
    duration = transcript.duration
    if duration is None and segments:
        duration = segments[-1].end
    return Transcript(
        segments=segments,
        language=transcript.language,
        language_probability=transcript.language_probability,
        duration=duration,
        source=transcript.source,
        metadata=dict(transcript.metadata),
    )
