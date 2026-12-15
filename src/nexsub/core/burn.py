"""Optional subtitle burn-in via the system ``ffmpeg`` binary.

ffmpeg is not a Python dependency; it is detected at call time and a helpful
error is raised when it is missing. Nothing here is specific to Colab.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path


def ffmpeg_available() -> bool:
    """True when an ``ffmpeg`` executable is on ``PATH``."""
    return shutil.which("ffmpeg") is not None


def escape_filter_path(path: str | Path) -> str:
    """Escape a filename for use as an ffmpeg filter option."""
    value = str(path).replace("\\", "/")
    value = value.replace(":", "\\:")
    # Inside an ffmpeg single-quoted string a literal quote is written as
    # '\'' (close quote, escaped quote, reopen quote); \' alone is not enough.
    value = value.replace("'", "'\\''")
    return f"'{value}'"


def build_subtitles_filter(
    subtitles: str | Path,
    *,
    font_size: int | None = None,
    font_name: str | None = None,
    outline: float | None = None,
    margin_v: int | None = None,
) -> str:
    """Build the ``-vf`` expression that renders a subtitle file."""
    expression = f"subtitles={escape_filter_path(subtitles)}"
    style: list[str] = []
    if font_size is not None:
        style.append(f"FontSize={int(font_size)}")
    if font_name:
        style.append(f"FontName={font_name.replace(',', ' ')}")
    if outline is not None:
        style.append(f"Outline={outline}")
    if margin_v is not None:
        style.append(f"MarginV={int(margin_v)}")
    if style:
        expression += f":force_style='{','.join(style)}'"
    return expression


def burn_subtitles(
    video: str | Path,
    subtitles: str | Path,
    output: str | Path | None = None,
    *,
    font_size: int | None = None,
    font_name: str | None = None,
    outline: float | None = None,
    margin_v: int | None = None,
    crf: int = 23,
    preset: str = "medium",
    overwrite: bool = False,
    extra_args: Sequence[str] | None = None,
) -> Path:
    """Render ``subtitles`` into ``video`` and return the output path.

    The video stream is re-encoded with libx264; audio is copied. When
    ``output`` is omitted the result is written next to the input with a
    ``.burned`` suffix.
    """
    if not ffmpeg_available():
        raise RuntimeError(
            "ffmpeg was not found on PATH. Install it (for example "
            "`apt install ffmpeg`, `brew install ffmpeg`, or the Docker image) "
            "and try again."
        )

    video_path = Path(video).expanduser()
    subtitle_path = Path(subtitles).expanduser()
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")
    if not subtitle_path.exists():
        raise FileNotFoundError(f"Subtitle file not found: {subtitle_path}")

    if output is None:
        target = video_path.with_name(f"{video_path.stem}.burned{video_path.suffix}")
    else:
        target = Path(output).expanduser()
    if target.resolve() == video_path.resolve():
        raise ValueError("Output path must differ from the input video")
    if target.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)

    video_filter = build_subtitles_filter(
        subtitle_path,
        font_size=font_size,
        font_name=font_name,
        outline=outline,
        margin_v=margin_v,
    )
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y" if overwrite else "-n",
        "-i",
        str(video_path),
        "-vf",
        video_filter,
        "-c:a",
        "copy",
        "-c:v",
        "libx264",
        "-crf",
        str(crf),
        "-preset",
        preset,
    ]
    command.extend(extra_args or ())
    command.append(str(target))

    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        tail = "\n".join(detail.splitlines()[-10:])
        raise RuntimeError(f"ffmpeg failed (exit {result.returncode}):\n{tail}")
    return target
