"""CUDA library discovery and fallback tests (no GPU required)."""

from __future__ import annotations

import os
import sys

import pytest

from nexsub.core import device


def test_nvidia_library_dirs_finds_wheel_layout(tmp_path, monkeypatch):
    lib = tmp_path / "nvidia" / "cublas" / "lib"
    lib.mkdir(parents=True)
    monkeypatch.setattr(sys, "path", [str(tmp_path), *sys.path])

    assert str(lib) in device.nvidia_library_dirs()


def test_cuda_library_dirs_respects_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXSUB_CUDA_LIB_DIRS", str(tmp_path))

    dirs = device.cuda_library_dirs()

    assert str(tmp_path) in dirs
    assert len(dirs) == len(set(dirs))


def test_cuda_library_dirs_skips_missing_paths(tmp_path, monkeypatch):
    missing = tmp_path / "nope"
    monkeypatch.setenv("NEXSUB_CUDA_LIB_DIRS", str(missing))

    assert str(missing) not in device.cuda_library_dirs()


@pytest.mark.skipif(os.name == "nt", reason="LD_LIBRARY_PATH is POSIX-only")
def test_configure_cuda_libraries_updates_loader_path(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXSUB_CUDA_LIB_DIRS", str(tmp_path))
    monkeypatch.setenv("LD_LIBRARY_PATH", "/existing")

    result = device.configure_cuda_libraries(force=True)

    assert str(tmp_path) in result["dirs"]
    # The dummy directory holds no shareable objects, so nothing is preloaded.
    assert result["loaded"] == []
    assert str(tmp_path) in os.environ["LD_LIBRARY_PATH"].split(os.pathsep)


@pytest.mark.parametrize(
    "message",
    [
        "Library libcublas.so.12 is not found or cannot be loaded",
        "libcudnn_ops.so.9: cannot open shared object file: No such file or directory",
        "CUDA driver version is insufficient for CUDA runtime version",
    ],
)
def test_missing_cuda_library_errors_are_detected(message):
    assert device.is_cuda_runtime_error(RuntimeError(message))


def test_out_of_memory_is_not_a_library_error():
    assert not device.is_cuda_runtime_error(RuntimeError("CUDA failed with error out of memory"))


def test_unrelated_errors_are_not_mistaken_for_cuda_problems():
    assert not device.is_cuda_runtime_error(RuntimeError("model not found"))
