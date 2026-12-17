"""Pick a compute device and precision without requiring PyTorch.

CTranslate2 (the runtime behind faster-whisper) reports the number of usable
CUDA devices, so no GPU stack needs to be imported to make this decision.
"""

from __future__ import annotations

import logging
import os
import sys
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

# CUDA runtime libraries shipped as ``nvidia-*-cu12`` wheels (used by PyTorch,
# Colab, and many CI images) live in ``<site-packages>/nvidia/<name>/lib``.
_NVIDIA_PACKAGES = ("cublas", "cudnn", "cuda_runtime", "cufft", "curand")

# Order matters: libcublasLt must be resolvable before libcublas, and cuDNN 9
# splits its runtime into several libraries.
_PRELOAD_PATTERNS = (
    "libcublasLt.so*",
    "libcublas.so*",
    "libcudart.so*",
    "libcudnn*.so*",
)

_CUDA_ERROR_MARKERS = (
    "libcublas",
    "libcudnn",
    "libcudart",
    "cublas64_",
    "cudnn64_",
    "cuda driver",
    "cuda-capable device",
    "no cuda",
    "cuda failed",
)

# Half precision needs a CUDA GPU; CTranslate2 refuses these on the CPU.
_FP16_COMPUTE_TYPES = ("float16", "int8_float16")

_configured: dict[str, list[str]] | None = None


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


def _dedupe(paths: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for raw in paths:
        path = Path(raw)
        if not path.is_dir():
            continue
        key = str(path.resolve())
        if key in seen:
            continue
        seen.add(key)
        unique.append(str(path))
    return unique


def nvidia_library_dirs() -> list[str]:
    """``lib`` directories of ``nvidia-*-cu12`` wheels found on ``sys.path``."""
    found: list[str] = []
    for entry in sys.path:
        if not entry:
            continue
        for package in _NVIDIA_PACKAGES:
            lib = Path(entry) / "nvidia" / package / "lib"
            if lib.is_dir():
                found.append(str(lib))
    return _dedupe(found)


def cuda_library_dirs() -> list[str]:
    """Directories that may hold libcublas/libcudnn on this machine.

    Checks ``NEXSUB_CUDA_LIB_DIRS`` first (``os.pathsep``-separated), then the
    ``nvidia-*-cu12`` wheels, then ``CUDA_HOME``/``CUDA_PATH`` and the usual
    ``/usr/local/cuda*`` layout. Only existing directories are returned, in
    priority order and without duplicates.
    """
    candidates: list[str] = []

    extra = os.environ.get("NEXSUB_CUDA_LIB_DIRS", "")
    candidates.extend(part for part in extra.split(os.pathsep) if part.strip())

    candidates.extend(nvidia_library_dirs())

    for variable in ("CUDA_HOME", "CUDA_PATH", "CUDA_ROOT"):
        root = os.environ.get(variable, "").strip()
        if root:
            candidates.append(str(Path(root) / "lib64"))

    local = Path("/usr/local")
    if local.is_dir():
        for pattern in ("cuda*/lib64", "cuda*/targets/*/lib"):
            candidates.extend(str(path) for path in sorted(local.glob(pattern)))

    return _dedupe(candidates)


def _iter_cuda_libraries(directories: list[str]) -> list[Path]:
    libraries: list[Path] = []
    for directory in directories:
        for pattern in _PRELOAD_PATTERNS:
            libraries.extend(
                path for path in sorted(Path(directory).glob(pattern)) if path.is_file()
            )
    return libraries


def configure_cuda_libraries(force: bool = False) -> dict[str, list[str]]:
    """Make CUDA runtime libraries loadable in the current process.

    CTranslate2 ``dlopen``s ``libcublas``/``libcudnn`` by bare filename, which
    fails on images where the libraries are installed outside the default
    loader path (notably Colab and ``nvidia-*-cu12`` wheels). This appends the
    discovered directories to ``LD_LIBRARY_PATH`` and preloads the libraries
    with ``RTLD_GLOBAL`` so the later ``dlopen`` resolves them.

    Never raises; returns ``{"dirs": [...], "loaded": [...]}`` for diagnostics.
    """
    global _configured
    if _configured is not None and not force:
        return _configured

    directories = cuda_library_dirs()
    loaded: list[str] = []

    if directories:
        variable = "PATH" if os.name == "nt" else "LD_LIBRARY_PATH"
        current = [part for part in os.environ.get(variable, "").split(os.pathsep) if part]
        missing = [directory for directory in directories if directory not in current]
        if missing:
            os.environ[variable] = os.pathsep.join(missing + current)

        try:
            import ctypes
        except ImportError:  # pragma: no cover - ctypes is part of the stdlib
            ctypes = None  # type: ignore[assignment]
        flags = getattr(ctypes, "RTLD_GLOBAL", 0) if ctypes is not None else 0
        for library in _iter_cuda_libraries(directories):
            if ctypes is None:
                break
            try:
                ctypes.CDLL(str(library), mode=flags)
            except OSError as exc:
                logger.debug("Could not preload %s: %s", library, exc)
                continue
            loaded.append(str(library))
            logger.debug("Preloaded CUDA library %s", library)

    _configured = {"dirs": directories, "loaded": loaded}
    return _configured


def is_cuda_runtime_error(exc: BaseException) -> bool:
    """True when ``exc`` looks like a missing/incompatible CUDA runtime.

    Out-of-memory errors are deliberately excluded: retrying those on the CPU
    would hide the real problem behind a much slower run.
    """
    message = str(exc).lower()
    if "out of memory" in message:
        return False
    return any(marker in message for marker in _CUDA_ERROR_MARKERS)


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
        # CPU only supports a subset of compute types; keep the fallback usable
        # and make the warning describe what actually happens.
        precision = "int8"
        warning = (
            "CUDA was requested but no compatible GPU was detected. "
            "Falling back to CPU with int8 quantization."
        )

    if precision == "auto":
        precision = "float16" if resolved == "cuda" else "int8"

    if resolved == "cpu" and precision in _FP16_COMPUTE_TYPES:
        message = (
            f"compute_type {precision!r} needs a CUDA GPU, so int8 will be used on "
            "the CPU. Pass --device cuda, or pick int8, int8_float32, float32, or "
            "bfloat16 for CPU runs."
        )
        precision = "int8"
        warning = f"{warning} {message}" if warning else message

    if warning:
        logger.warning(warning)

    return DeviceSelection(
        device=resolved,
        compute_type=precision,
        cuda_devices=cuda_devices,
        warning=warning,
    )
