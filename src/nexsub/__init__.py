"""nexsub: subtitle generation with faster-whisper.

Works on Colab, laptops, and servers::

    import nexsub

    transcript = nexsub.transcribe("input.mp4")
    nexsub.write(transcript, "input.srt")
"""

from __future__ import annotations

from .__about__ import __version__
from .api import GenerationResult, generate, transcribe
from .core.formats import SUPPORTED_FORMATS, dumps, to_json, to_srt, to_txt, to_vtt, write
from .core.models import Segment, Transcript
from .core.segmenter import SegmentationConfig
from .env import Runtime, detect_runtime, runtime_info

__all__ = [
    "SUPPORTED_FORMATS",
    "GenerationResult",
    "Runtime",
    "Segment",
    "SegmentationConfig",
    "Transcript",
    "__version__",
    "detect_runtime",
    "dumps",
    "generate",
    "runtime_info",
    "to_json",
    "to_srt",
    "to_txt",
    "to_vtt",
    "transcribe",
    "write",
]
