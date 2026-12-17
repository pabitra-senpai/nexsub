"""Engine behaviour when the CUDA runtime is unusable.

A fake ``faster_whisper`` module keeps these tests independent of the optional
dependency; they exercise the retry-on-CPU path that Gradio/Colab users hit
when libcublas or libcudnn cannot be loaded.
"""

from __future__ import annotations

import sys
import types

import pytest

from nexsub.core.device import DeviceSelection
from nexsub.engines import faster_whisper as fw
from nexsub.engines.base import TranscribeOptions


def _fake_whisper(model_factory):
    return types.SimpleNamespace(WhisperModel=model_factory)


def _force_cuda(monkeypatch):
    monkeypatch.setattr(
        fw,
        "resolve_device",
        lambda device="auto", compute="auto": DeviceSelection("cuda", "float16", 1),
    )
    monkeypatch.setattr(fw, "configure_cuda_libraries", lambda: {"dirs": [], "loaded": []})


def test_missing_cuda_libraries_fall_back_to_cpu(monkeypatch):
    attempts = []

    class WhisperModel:
        def __init__(self, model_size, **options):
            attempts.append((model_size, options))
            if len(attempts) == 1:
                raise RuntimeError("Library libcublas.so.12 is not found or cannot be loaded")

    monkeypatch.setitem(sys.modules, "faster_whisper", _fake_whisper(WhisperModel))
    _force_cuda(monkeypatch)

    engine = fw.FasterWhisperEngine("small")

    assert engine.device == "cpu"
    assert engine.compute_type == "int8"
    assert engine.device_warning is not None
    assert "CPU" in engine.device_warning
    assert attempts[0][1]["device"] == "cuda"
    assert attempts[1][0] == "small"
    assert attempts[1][1]["device"] == "cpu"
    assert attempts[1][1]["compute_type"] == "int8"


def test_unrelated_load_errors_are_not_swallowed(monkeypatch):
    class WhisperModel:
        def __init__(self, model_size, **options):
            raise ValueError("bad model name")

    monkeypatch.setitem(sys.modules, "faster_whisper", _fake_whisper(WhisperModel))
    _force_cuda(monkeypatch)

    with pytest.raises(ValueError, match="bad model name"):
        fw.FasterWhisperEngine("nope")


def test_out_of_memory_is_not_retried_on_cpu(monkeypatch):
    class WhisperModel:
        def __init__(self, model_size, **options):
            raise RuntimeError("CUDA failed with error out of memory")

    monkeypatch.setitem(sys.modules, "faster_whisper", _fake_whisper(WhisperModel))
    _force_cuda(monkeypatch)

    with pytest.raises(RuntimeError, match="out of memory"):
        fw.FasterWhisperEngine("large-v3")


def test_cpu_selection_skips_cuda_library_setup(monkeypatch):
    calls = []

    class WhisperModel:
        def __init__(self, model_size, **options):
            self.options = options

    monkeypatch.setitem(sys.modules, "faster_whisper", _fake_whisper(WhisperModel))
    monkeypatch.setattr(
        fw,
        "resolve_device",
        lambda device="auto", compute="auto": DeviceSelection("cpu", "int8", 0),
    )
    monkeypatch.setattr(
        fw,
        "configure_cuda_libraries",
        lambda **kwargs: calls.append(kwargs) or {"dirs": [], "loaded": []},
    )

    engine = fw.FasterWhisperEngine("small")

    assert calls == []
    assert engine.device == "cpu"
    assert engine._model.options["device"] == "cpu"


def test_on_segment_is_called_for_every_raw_segment(monkeypatch, tmp_path):
    class WhisperModel:
        def __init__(self, model_size, **options):
            pass

        def transcribe(self, media, **kwargs):
            raw = types.SimpleNamespace(start=0.0, end=1.0, text="live")
            info = types.SimpleNamespace(duration=1.0, language="en", language_probability=0.9)
            return iter([raw]), info

    monkeypatch.setitem(sys.modules, "faster_whisper", _fake_whisper(WhisperModel))
    monkeypatch.setattr(
        fw,
        "resolve_device",
        lambda device="auto", compute="auto": DeviceSelection("cpu", "int8", 0),
    )
    engine = fw.FasterWhisperEngine("tiny")
    options = TranscribeOptions()
    seen: list = []
    options.on_segment = seen.append
    engine.transcribe(tmp_path / "clip.wav", options)
    assert [segment.text for segment in seen] == ["live"]
