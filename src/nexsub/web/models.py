"""Data models for the web job queue."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class JobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    ERROR = "error"


@dataclass
class Job:
    id: str
    input_path: Path
    output_dir: Path
    options: dict[str, Any]
    status: JobStatus = JobStatus.QUEUED
    progress: float = 0.0
    message: str = "Queued"
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    started_at: float | None = None
    finished_at: float | None = None
    segments: list[dict[str, Any]] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)
    file_sizes: dict[str, int] = field(default_factory=dict)
    language: str | None = None
    duration: float | None = None
    error: str | None = None

    @property
    def elapsed(self) -> float:
        end = self.finished_at or time.time()
        if self.started_at is None:
            return 0.0
        return max(0.0, end - self.started_at)

    @property
    def eta(self) -> float | None:
        if self.status in {JobStatus.DONE, JobStatus.ERROR}:
            return 0.0
        if self.progress <= 0:
            return None
        return max(0.0, self.elapsed * (1.0 - self.progress) / self.progress)

    def public(self) -> dict[str, Any]:
        """JSON-safe snapshot sent to REST clients and new WebSocket clients."""
        return {
            "id": self.id,
            "status": self.status.value,
            "progress": round(min(max(self.progress, 0.0), 1.0), 4),
            "message": self.message,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "elapsed": round(self.elapsed, 2),
            "eta": None if self.eta is None else round(self.eta, 2),
            "segments": list(self.segments),
            "files": dict(self.files),
            "file_sizes": dict(self.file_sizes),
            "language": self.language,
            "duration": self.duration,
            "error": self.error,
            "options": dict(self.options),
        }


def segment_event(segment: Any) -> dict[str, Any]:
    """Convert a :class:`~nexsub.core.models.Segment` into a WS event payload."""
    return {
        "id": segment.id,
        "start": round(float(segment.start), 3),
        "end": round(float(segment.end), 3),
        "text": segment.text,
    }
