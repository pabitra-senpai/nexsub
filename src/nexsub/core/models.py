"""Data structures shared by every part of nexsub.

The core package is deliberately runtime agnostic: nothing in ``nexsub.core``
imports Colab, Gradio, or any other host-specific library.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Segment:
    """A single subtitle cue.

    Times are expressed in seconds from the start of the media. Text is
    normalised to a single line with collapsed whitespace, because subtitle
    line wrapping belongs to the renderer (see :mod:`nexsub.core.formats`).
    """

    start: float
    end: float
    text: str
    id: int | None = None

    def __post_init__(self) -> None:
        self.start = max(0.0, float(self.start))
        self.end = max(self.start, float(self.end))
        self.text = " ".join(str(self.text).split())
        if self.id is not None:
            self.id = int(self.id)

    @property
    def duration(self) -> float:
        return self.end - self.start

    @property
    def is_empty(self) -> bool:
        return not self.text

    def shifted(self, offset: float) -> Segment:
        """Return a copy moved by ``offset`` seconds (clamped at zero)."""
        start = self.start + offset
        end = self.end + offset
        if start < 0:
            shift = -start
            start += shift
            end += shift
        return Segment(
            start=start,
            end=max(start, end),
            text=self.text,
            id=self.id,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "text": self.text,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, id: int | None = None) -> Segment:
        return cls(
            start=float(data["start"]),
            end=float(data["end"]),
            text=str(data.get("text", "")),
            id=id if id is not None else data.get("id"),
        )


@dataclass
class Transcript:
    """An ordered collection of cues plus language metadata."""

    segments: list[Segment] = field(default_factory=list)
    language: str | None = None
    language_probability: float | None = None
    duration: float | None = None
    source: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.segments = list(self.segments)

    def __iter__(self) -> Iterator[Segment]:
        return iter(self.segments)

    def __len__(self) -> int:
        return len(self.segments)

    @property
    def is_empty(self) -> bool:
        return not any(segment.text for segment in self.segments)

    @property
    def text(self) -> str:
        return "\n".join(segment.text for segment in self.segments if segment.text)

    def with_segments(self, segments: Iterable[Segment]) -> Transcript:
        """Return a copy with replaced segments and all other metadata intact."""
        return Transcript(
            segments=list(segments),
            language=self.language,
            language_probability=self.language_probability,
            duration=self.duration,
            source=self.source,
            metadata=dict(self.metadata),
        )

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "segments": [segment.to_dict() for segment in self.segments],
        }
        if self.language is not None:
            data["language"] = self.language
        if self.language_probability is not None:
            data["language_probability"] = round(float(self.language_probability), 4)
        if self.duration is not None:
            data["duration"] = round(float(self.duration), 3)
        if self.source is not None:
            data["source"] = self.source
        if self.metadata:
            data["metadata"] = self.metadata
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Transcript:
        segments = [
            Segment.from_dict(item, id=index)
            for index, item in enumerate(data.get("segments", []), start=1)
        ]
        return cls(
            segments=segments,
            language=data.get("language"),
            language_probability=data.get("language_probability"),
            duration=data.get("duration"),
            source=data.get("source"),
            metadata=dict(data.get("metadata") or {}),
        )
