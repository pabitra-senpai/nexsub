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
    ``max_duration`` limits merged and grouped cues; it never shortens a cue,
    because dropping the tail would leave that audio without subtitles.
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


def _split_words_by_limits(
    text: str, max_chars: int, max_duration: float, start: float, duration: float
) -> list[Segment]:
    """Assign word-level timings and group words within both limits.

    ``max_duration`` decides when a group is closed, it never truncates a cue:
    a single word whose span exceeds ``max_duration`` (slow speech, music, a
    hallucinated segment) keeps its real start and end so no part of the audio
    is left without a cue. Text is still kept within ``max_chars``.
    """
    words = text.split()
    if not words:
        return []
    total_chars = sum(len(word) for word in words)
    timed: list[tuple[float, float, str]] = []
    elapsed = 0
    for word in words:
        word_start = start + duration * (elapsed / total_chars)
        elapsed += len(word)
        word_end = start + duration * (elapsed / total_chars)
        timed.append((word_start, word_end, word))

    # A single over-long word still has to respect max_chars.
    expanded: list[tuple[float, float, str]] = []
    for word_start, word_end, word in timed:
        if len(word) > max_chars:
            pieces = _hard_split(word, max_chars)
            step = (word_end - word_start) / len(pieces)
            for index, piece in enumerate(pieces):
                expanded.append(
                    (word_start + index * step, word_start + (index + 1) * step, piece)
                )
        else:
            expanded.append((word_start, word_end, word))
    timed = expanded

    output: list[Segment] = []
    chunk_start = timed[0][0]
    chunk_end = timed[0][1]
    chunk_text = timed[0][2]
    for word_start, word_end, word in timed[1:]:
        combined = f"{chunk_text} {word}"
        if len(combined) <= max_chars and word_end - chunk_start <= max_duration:
            chunk_text = combined
            chunk_end = word_end
            continue
        output.append(Segment(chunk_start, chunk_end, chunk_text))
        chunk_start, chunk_end, chunk_text = word_start, word_end, word
    output.append(Segment(chunk_start, chunk_end, chunk_text))
    return output


def split_segment(
    segment: Segment, max_chars: int = 84, max_duration: float | None = None
) -> list[Segment]:
    """Split one long cue, distributing its duration by character count.

    When ``max_duration`` is supplied, timing is distributed at word level and
    words are grouped so that no resulting cue exceeds either limit.
    """
    if max_duration is not None and max_duration > 0:
        return _split_words_by_limits(
            segment.text, max_chars, max_duration, segment.start, segment.duration
        )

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
        split.extend(split_segment(segment, config.max_chars, config.max_duration))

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
