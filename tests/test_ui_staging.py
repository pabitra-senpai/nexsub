"""Tests for the web UI's download staging.

Gradio is not required: :func:`nexsub.ui._stage_outputs` only touches the
filesystem, and download links are the part of the UI most likely to break.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

from nexsub.api import GenerationResult
from nexsub.core.models import Segment, Transcript
from nexsub.ui import _human_size, _stage_outputs


def _result(files: dict[str, Path], burned: Path | None = None) -> GenerationResult:
    transcript = Transcript(segments=[Segment(0.0, 1.0, "hello")], language="en", duration=1.0)
    return GenerationResult(transcript=transcript, files=files, burned_video=burned)


def test_stage_outputs_copies_files_and_zips_subtitles(tmp_path: Path) -> None:
    srt = tmp_path / "talk.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nhello\n", encoding="utf-8")
    vtt = tmp_path / "talk.vtt"
    vtt.write_text("WEBVTT\n", encoding="utf-8")
    video = tmp_path / "talk.burned.mp4"
    video.write_bytes(b"\x00" * 4096)

    staged, zip_path = _stage_outputs(_result({"srt": srt, "vtt": vtt}, video), "talk")

    assert [Path(path).name for path in staged] == ["talk.srt", "talk.vtt", "talk.burned.mp4"]
    for path in staged:
        target = Path(path)
        assert target.is_file()
        # Staged outside the caller's output directory, in a private folder.
        assert target.parent != tmp_path
        assert target.parent.name.startswith("nexsub_ui_")

    # The ZIP holds the subtitle files but not the already-compressed video.
    with zipfile.ZipFile(zip_path) as archive:
        assert sorted(archive.namelist()) == ["talk.srt", "talk.vtt"]
    assert Path(zip_path).name == "talk_subtitles.zip"


def test_stage_outputs_dedupes_identical_names(tmp_path: Path) -> None:
    first = tmp_path / "one"
    second = tmp_path / "two"
    first.mkdir()
    second.mkdir()
    (first / "talk.srt").write_text("first", encoding="utf-8")
    (second / "talk.srt").write_text("second", encoding="utf-8")

    staged, _ = _stage_outputs(_result({"srt": first / "talk.srt", "other": second / "talk.srt"}), "talk")

    names = [Path(path).name for path in staged]
    assert names == ["talk.srt", "talk_1.srt"]
    assert [Path(path).read_text(encoding="utf-8") for path in staged] == ["first", "second"]


def test_stage_outputs_without_burned_video(tmp_path: Path) -> None:
    srt = tmp_path / "clip.srt"
    srt.write_text("1\n", encoding="utf-8")

    staged, zip_path = _stage_outputs(_result({"srt": srt}), "clip")

    assert len(staged) == 1
    with zipfile.ZipFile(zip_path) as archive:
        assert archive.namelist() == ["clip.srt"]


def test_human_size() -> None:
    assert _human_size(512) == "512 B"
    assert _human_size(2048) == "2.0 KB"
    assert _human_size(5 * 1024 * 1024) == "5.0 MB"
