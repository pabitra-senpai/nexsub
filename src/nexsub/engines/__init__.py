"""Speech-to-text engines.

The default engine is faster-whisper. Importing this package is cheap because
engine modules are loaded on demand by :mod:`nexsub.engines.base`.
"""

from __future__ import annotations

from .base import (
    Engine,
    ProgressCallback,
    TranscribeOptions,
    available_engines,
    create_engine,
    get_engine_class,
    register_engine,
)

__all__ = [
    "Engine",
    "ProgressCallback",
    "TranscribeOptions",
    "available_engines",
    "create_engine",
    "get_engine_class",
    "register_engine",
]
