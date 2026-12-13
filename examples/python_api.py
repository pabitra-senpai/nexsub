"""Transcribe a local media file and write SRT and VTT subtitles.

Usage:
    python examples/python_api.py path/to/media.mp4
"""

from __future__ import annotations

import sys

import nexsub


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python examples/python_api.py MEDIA_FILE", file=sys.stderr)
        return 2

    result = nexsub.generate(sys.argv[1], formats=["srt", "vtt"], model="small")

    print(f"language: {result.transcript.language or 'unknown'}")
    print(f"cues:     {len(result.transcript)}")
    for fmt, path in result.files.items():
        print(f"{fmt}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
