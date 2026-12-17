"""Device auto-detection tests (no GPU required)."""

from __future__ import annotations

import logging

import pytest

from nexsub.core import device


def test_auto_falls_back_to_cpu_with_warning(monkeypatch, caplog):
    monkeypatch.setattr(device, "detect_cuda_devices", lambda: 0)
    with caplog.at_level(logging.WARNING):
        selection = device.resolve_device("auto", "auto")
    assert selection.device == "cpu"
    assert selection.compute_type == "int8"
    assert selection.warning is not None
    assert "CPU" in selection.warning
    assert "No CUDA device" in caplog.text


def test_auto_prefers_cuda(monkeypatch):
    monkeypatch.setattr(device, "detect_cuda_devices", lambda: 2)
    selection = device.resolve_device("auto", "auto")
    assert selection.device == "cuda"
    assert selection.compute_type == "float16"
    assert selection.warning is None
    assert selection.cuda_devices == 2


def test_requested_cuda_without_gpu_warns_and_falls_back(monkeypatch):
    monkeypatch.setattr(device, "detect_cuda_devices", lambda: 0)
    selection = device.resolve_device("cuda", "auto")
    assert selection.device == "cpu"
    assert selection.warning is not None
    assert "requested" in selection.warning


def test_explicit_cpu_does_not_warn(monkeypatch):
    monkeypatch.setattr(device, "detect_cuda_devices", lambda: 1)
    selection = device.resolve_device("cpu", "float32")
    assert selection.device == "cpu"
    assert selection.compute_type == "float32"
    assert selection.warning is None


def test_gpu_alias(monkeypatch):
    monkeypatch.setattr(device, "detect_cuda_devices", lambda: 1)
    assert device.resolve_device("gpu", "auto").device == "cuda"


def test_invalid_device_raises():
    with pytest.raises(ValueError, match="Unsupported device"):
        device.resolve_device("tpu", "auto")


@pytest.mark.parametrize("precision", ["float16", "int8_float16"])
def test_half_precision_on_cpu_falls_back_to_int8(monkeypatch, caplog, precision):
    monkeypatch.setattr(device, "detect_cuda_devices", lambda: 1)
    with caplog.at_level(logging.WARNING):
        selection = device.resolve_device("cpu", precision)
    assert selection.device == "cpu"
    assert selection.compute_type == "int8"
    assert selection.warning is not None
    assert precision in selection.warning
    assert "int8" in caplog.text
