"""Runtime detection: Colab, a local machine, or a server/container.

This is the only module allowed to know about Colab. It never imports
``google.colab``; it detects the environment from module state, environment
variables, and filesystem markers, so the same wheel works everywhere.
"""

from __future__ import annotations

import importlib.util
import os
import platform
import sys
from enum import Enum
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any


class Runtime(str, Enum):
    """Where nexsub is currently running."""

    COLAB = "colab"
    SERVER = "server"
    LOCAL = "local"


def _is_colab() -> bool:
    if "google.colab" in sys.modules:
        return True
    if os.environ.get("COLAB_RELEASE_TAG") or os.environ.get("COLAB_GPU"):
        return True
    try:
        return importlib.util.find_spec("google.colab") is not None
    except (ImportError, AttributeError, ValueError):
        return False


def in_container() -> bool:
    """True when running inside Docker, Podman, Kubernetes, or similar."""
    if Path("/.dockerenv").exists() or Path("/run/.containerenv").exists():
        return True
    try:
        cgroup = Path("/proc/1/cgroup").read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    markers = ("docker", "kubepods", "containerd", "podman", "lxc")
    return any(marker in cgroup for marker in markers)


def is_colab() -> bool:
    """True when running in Google Colab."""
    return _is_colab()


def _is_server() -> bool:
    if os.name == "nt" or sys.platform == "darwin":
        return False
    if in_container():
        return True
    return not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def detect_runtime() -> Runtime:
    """Detect the current runtime, honouring ``NEXSUB_RUNTIME`` overrides.

    Accepted override values are ``colab``, ``server``, and ``local``.
    """
    override = os.environ.get("NEXSUB_RUNTIME", "").strip().lower()
    if override:
        aliases = {"docker": "server", "container": "server"}
        override = aliases.get(override, override)
        try:
            return Runtime(override)
        except ValueError as exc:
            raise ValueError(
                f"NEXSUB_RUNTIME must be one of: colab, local, server (got {override!r})"
            ) from exc
    if _is_colab():
        return Runtime.COLAB
    if _is_server():
        return Runtime.SERVER
    return Runtime.LOCAL


def default_output_dir() -> Path:
    """Directory used when the caller does not choose one.

    ``NEXSUB_OUTPUT_DIR`` wins. On Colab the conventional ``/content`` volume
    is used when available; elsewhere a ``nexsub_outputs`` folder is created
    under the current working directory.
    """
    override = os.environ.get("NEXSUB_OUTPUT_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    if _is_colab():
        content = Path("/content")
        if content.is_dir():
            return content / "nexsub_outputs"
    return Path.cwd() / "nexsub_outputs"


def _package_version(distribution: str) -> str | None:
    try:
        return version(distribution)
    except PackageNotFoundError:
        return None


def runtime_info() -> dict[str, Any]:
    """A JSON-serialisable summary used by ``nexsub info`` and the UI."""
    from .core.burn import ffmpeg_available
    from .core.device import cuda_library_dirs, detect_cuda_devices

    runtime = detect_runtime()
    cuda_dirs = cuda_library_dirs()
    return {
        "runtime": runtime.value,
        "colab": _is_colab(),
        "container": in_container(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cuda_devices": detect_cuda_devices(),
        "cuda_library_dirs": cuda_dirs,
        "ffmpeg": ffmpeg_available(),
        "faster_whisper": _package_version("faster-whisper"),
        "av": _package_version("av"),
        "output_dir": str(default_output_dir()),
    }
