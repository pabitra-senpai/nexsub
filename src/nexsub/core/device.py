"""Pick a compute device and precision without requiring PyTorch.

CTranslate2 (the runtime behind faster-whisper) reports the number of usable
CUDA devices, so no GPU stack needs to be imported to make this decision.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeviceSelection:
    device: str
    compute_type: str
    cuda_devices: int = 0
    warning: str | None = None


def detect_cuda_devices() -> int:
    """Return the number of CUDA devices visible to CTranslate2 (0 on failure)."""
    try:
        import ctranslate2
    except Exception:  # pragma: no cover - only hit without the dependency
        return 0
    try:
        return int(ctranslate2.get_cuda_device_count())
    except Exception:
        return 0


def resolve_device(
    device: str | None = "auto", compute_type: str | None = "auto"
) -> DeviceSelection:
    """Resolve ``device``/``compute_type`` into a concrete pair.

    ``auto`` prefers CUDA when a GPU is visible and otherwise falls back to
    CPU with int8 quantization, emitting a clear warning. An explicit
    ``cuda`` request on a machine without a GPU also falls back to CPU rather
    than crashing, with a warning that mentions the request.
    """
    requested = (device or "auto").strip().lower()
    if requested == "gpu":
        requested = "cuda"
    precision = (compute_type or "auto").strip().lower()

    cuda_devices = detect_cuda_devices()
    warning: str | None = None
    resolved = requested

    if requested not in {"auto", "cpu", "cuda"}:
        raise ValueError(f"Unsupported device {device!r}; choose 'auto', 'cpu', or 'cuda'.")

    if requested == "auto":
        resolved = "cuda" if cuda_devices > 0 else "cpu"
        if resolved == "cpu":
            warning = (
                "No CUDA device detected: running on CPU with int8 quantization. "
                "CPU transcription is much slower; use a machine with a CUDA GPU "
                "for long files."
            )
    elif requested == "cuda" and cuda_devices == 0:
        resolved = "cpu"
        warning = (
            "CUDA was requested but no compatible GPU was detected. "
            "Falling back to CPU with int8 quantization."
        )

    if precision == "auto":
        precision = "float16" if resolved == "cuda" else "int8"

    if warning:
        logger.warning(warning)

    return DeviceSelection(
        device=resolved,
        compute_type=precision,
        cuda_devices=cuda_devices,
        warning=warning,
    )
