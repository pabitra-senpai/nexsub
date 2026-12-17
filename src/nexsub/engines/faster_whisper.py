"""faster-whisper engine (the default backend)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from ..core.device import (
    configure_cuda_libraries,
    is_cuda_runtime_error,
    resolve_device,
)
from ..core.models import Segment, Transcript
from .base import Engine, ProgressCallback, TranscribeOptions

logger = logging.getLogger(__name__)


class FasterWhisperEngine(Engine):
    """Run OpenAI Whisper models through the CTranslate2-based faster-whisper.

    The model is loaded eagerly so a misconfigured device or model name fails
    before the first file is processed.
    """

    name = "faster-whisper"

    def __init__(
        self,
        model_size: str = "small",
        device: str = "auto",
        compute_type: str = "auto",
        download_root: str | Path | None = None,
        local_files_only: bool = False,
        cpu_threads: int = 0,
        num_workers: int = 1,
        **model_kwargs: Any,
    ) -> None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:  # pragma: no cover - dependency is required
            raise ImportError(
                "faster-whisper is not installed. Install nexsub with "
                '`pip install nexsub` or `pip install "nexsub[ui]"`.'
            ) from exc

        selection = resolve_device(device, compute_type)
        self.model_size = model_size
        self.device = selection.device
        self.compute_type = selection.compute_type
        self.cuda_devices = selection.cuda_devices
        self.device_warning = selection.warning

        options: dict[str, Any] = {
            "device": selection.device,
            "compute_type": selection.compute_type,
            "local_files_only": local_files_only,
            "cpu_threads": cpu_threads,
            "num_workers": num_workers,
        }
        if download_root is not None:
            options["download_root"] = str(Path(download_root).expanduser())
        options.update(model_kwargs)

        if selection.device == "cuda":
            libraries = configure_cuda_libraries()
            if libraries["dirs"]:
                logger.debug("CUDA library directories: %s", ", ".join(libraries["dirs"]))

        try:
            self._model = WhisperModel(model_size, **options)
        except Exception as exc:
            if selection.device != "cuda" or not is_cuda_runtime_error(exc):
                raise
            self.device = "cpu"
            self.compute_type = "int8"
            self.device_warning = (
                "CUDA libraries are unavailable, so transcription will run on the "
                "CPU with int8 quantization. Install the CUDA 12 runtime "
                '(`pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"`), set '
                "NEXSUB_CUDA_LIB_DIRS, or pass --device cpu to silence this warning. "
                f"Original error: {exc}"
            )
            logger.warning(self.device_warning)
            options["device"] = "cpu"
            options["compute_type"] = "int8"
            self._model = WhisperModel(model_size, **options)

        logger.debug(
            "Loaded faster-whisper model %s on %s (%s)",
            model_size,
            self.device,
            self.compute_type,
        )

    def transcribe(
        self,
        media: str | Path,
        options: TranscribeOptions | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> Transcript:
        if self._model is None:
            raise RuntimeError("This engine has been closed; create a new one.")
        options = options or TranscribeOptions()

        raw_segments, info = self._model.transcribe(
            str(media),
            language=options.language,
            task=options.task,
            beam_size=options.beam_size,
            vad_filter=options.vad_filter,
            initial_prompt=options.initial_prompt,
            word_timestamps=options.word_timestamps,
        )

        duration = float(getattr(info, "duration", 0.0) or 0.0)
        segments: list[Segment] = []
        for raw in raw_segments:
            segment = Segment(start=raw.start, end=raw.end, text=raw.text)
            segments.append(segment)
            if options.on_segment is not None:
                options.on_segment(segment)
            if on_progress is not None:
                fraction = min(1.0, raw.end / duration) if duration > 0 else 0.0
                on_progress(fraction, f"{len(segments)} cues transcribed")

        if on_progress is not None:
            on_progress(1.0, "transcription finished")

        if not duration and segments:
            duration = segments[-1].end

        return Transcript(
            segments=segments,
            language=getattr(info, "language", None),
            language_probability=getattr(info, "language_probability", None),
            duration=duration or None,
            source=str(media),
            metadata={
                "engine": self.name,
                "model": self.model_size,
                "device": self.device,
                "compute_type": self.compute_type,
                "device_warning": self.device_warning,
                "task": options.task,
                "vad_filter": options.vad_filter,
            },
        )

    def close(self) -> None:
        self._model = None

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(model_size={self.model_size!r}, "
            f"device={self.device!r}, compute_type={self.compute_type!r})"
        )
