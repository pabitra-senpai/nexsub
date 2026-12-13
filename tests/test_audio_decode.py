"""Regression test for the faster-whisper / PyAV audio decoding path.

This does not load a model: it only verifies that ``decode_audio`` works with
the installed faster-whisper + PyAV pair. Skipped when faster-whisper is absent.
"""

from __future__ import annotations

import wave
from pathlib import Path

import pytest

pytest.importorskip("faster_whisper")

from faster_whisper.audio import decode_audio  # noqa: E402


def test_decode_audio_of_silent_wav(tmp_path: Path):
    target = tmp_path / "silence.wav"
    with wave.open(str(target), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16_000)
        handle.writeframes(b"\x00\x00" * 16_000)

    audio = decode_audio(str(target), sampling_rate=16_000)

    assert len(audio) > 0
