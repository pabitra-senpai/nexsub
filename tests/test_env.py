"""Runtime detection and output-directory defaults."""

from __future__ import annotations

from pathlib import Path

import pytest

from nexsub import env


def test_runtime_override(monkeypatch):
    monkeypatch.setenv("NEXSUB_RUNTIME", "colab")
    assert env.detect_runtime() is env.Runtime.COLAB
    monkeypatch.setenv("NEXSUB_RUNTIME", "local")
    assert env.detect_runtime() is env.Runtime.LOCAL
    monkeypatch.setenv("NEXSUB_RUNTIME", "docker")
    assert env.detect_runtime() is env.Runtime.SERVER


def test_invalid_runtime_override(monkeypatch):
    monkeypatch.setenv("NEXSUB_RUNTIME", "toaster")
    with pytest.raises(ValueError, match="NEXSUB_RUNTIME"):
        env.detect_runtime()


def test_output_dir_override(tmp_path: Path, monkeypatch):
    target = tmp_path / "subs"
    monkeypatch.setenv("NEXSUB_OUTPUT_DIR", str(target))
    assert env.default_output_dir() == target


def test_runtime_info_shape(monkeypatch):
    monkeypatch.setenv("NEXSUB_RUNTIME", "local")
    info = env.runtime_info()
    assert info["runtime"] == "local"
    assert isinstance(info["cuda_devices"], int)
    assert isinstance(info["cuda_library_dirs"], list)
    assert isinstance(info["ffmpeg"], bool)
    assert "faster_whisper" in info
    assert "av" in info
    assert "output_dir" in info
