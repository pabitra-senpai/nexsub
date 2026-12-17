"""Engine interface and registry.

Engines are resolved lazily so importing :mod:`nexsub` never imports
faster-whisper (or any other heavy dependency) until transcription starts.
"""

from __future__ import annotations

import importlib
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from ..core.models import Segment, Transcript

ProgressCallback = Callable[[float, str], None]
"""Called with a progress fraction in ``[0, 1]`` and a short status message."""


@dataclass
class TranscribeOptions:
    """Options shared by ASR engines."""

    language: str | None = None
    task: str = "transcribe"
    beam_size: int = 5
    vad_filter: bool = True
    initial_prompt: str | None = None
    word_timestamps: bool = False
    on_segment: Callable[[Segment], None] | None = None

    def __post_init__(self) -> None:
        if self.language:
            self.language = self.language.strip().lower() or None
            if self.language == "auto":
                self.language = None
        if self.task not in {"transcribe", "translate"}:
            raise ValueError("task must be 'transcribe' or 'translate'")
        if self.beam_size < 1:
            raise ValueError("beam_size must be at least 1")


class Engine(ABC):
    """Base class for speech-to-text backends."""

    name: ClassVar[str] = ""

    @abstractmethod
    def transcribe(
        self,
        media: str | Path,
        options: TranscribeOptions | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> Transcript:
        """Transcribe ``media`` into a :class:`Transcript`."""

    def close(self) -> None:  # noqa: B027 - optional hook; not every engine holds resources
        """Release model resources. Safe to call multiple times."""


# Built-in engines are imported only when requested.
_BUILTIN_ENGINES: dict[str, tuple[str, str]] = {
    "faster-whisper": ("nexsub.engines.faster_whisper", "FasterWhisperEngine"),
}
_REGISTRY: dict[str, type[Engine]] = {}


def _normalise_name(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def register_engine(engine_cls: type[Engine]) -> type[Engine]:
    """Register a custom engine class under its ``name``."""
    if not issubclass(engine_cls, Engine):
        raise TypeError("engine_cls must subclass nexsub.engines.base.Engine")
    name = _normalise_name(engine_cls.name)
    if not name:
        raise ValueError("engine classes must define a non-empty name")
    _REGISTRY[name] = engine_cls
    return engine_cls


def available_engines() -> list[str]:
    """Names of built-in and registered engines."""
    return sorted(set(_BUILTIN_ENGINES) | set(_REGISTRY))


def get_engine_class(name: str = "faster-whisper") -> type[Engine]:
    key = _normalise_name(name)
    if key in _REGISTRY:
        return _REGISTRY[key]
    if key in _BUILTIN_ENGINES:
        module_name, class_name = _BUILTIN_ENGINES[key]
        module = importlib.import_module(module_name)
        engine_cls = getattr(module, class_name)
        _REGISTRY[key] = engine_cls
        return engine_cls
    raise ValueError(
        f"Unknown engine {name!r}. Available engines: {', '.join(available_engines())}."
    )


def create_engine(name: str = "faster-whisper", **options) -> Engine:
    """Instantiate an engine by name."""
    return get_engine_class(name)(**options)
