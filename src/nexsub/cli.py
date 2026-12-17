"""Command-line interface: ``nexsub transcribe`` and ``nexsub info``."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from .__about__ import __version__
from .api import generate
from .core.formats import normalise_format
from .core.segmenter import SegmentationConfig
from .env import default_output_dir, runtime_info

EXAMPLES = """examples:
  nexsub transcribe talk.mp4
  nexsub transcribe talk.mp4 -f srt,vtt,json -o subs/
  nexsub transcribe interview.m4a --model medium --language en
  nexsub transcribe talk.mp4 --translate bn
  nexsub transcribe talk.mp4 --burn
  nexsub info
"""


class _ProgressPrinter:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled
        self.interactive = enabled and sys.stderr.isatty()
        self._active = False

    def __call__(self, fraction: float, message: str) -> None:
        if not self.enabled:
            return
        percent = max(0.0, min(1.0, fraction)) * 100
        if self.interactive:
            self._active = True
            text = f"{message[:48]:<48} {percent:5.1f}%"
            print(f"\r{text}", end="", file=sys.stderr, flush=True)
        elif message:
            print(message, file=sys.stderr, flush=True)

    def finish(self) -> None:
        if self._active:
            print(file=sys.stderr)
            self._active = False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nexsub",
        description="Generate subtitles from audio or video with faster-whisper.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"nexsub {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    transcribe = subparsers.add_parser(
        "transcribe",
        help="Transcribe a file and write subtitles",
        description="Transcribe an audio or video file and write subtitle files.",
    )
    transcribe.add_argument("input", help="audio or video file")
    transcribe.add_argument(
        "-o",
        "--output-dir",
        help="directory for subtitle files (default: the input file's directory)",
    )
    transcribe.add_argument(
        "-f",
        "--format",
        dest="formats",
        default="srt",
        help="comma-separated formats: srt, vtt, txt, json (default: srt)",
    )
    transcribe.add_argument(
        "--model",
        default="small",
        help="Whisper model name or local path (default: small)",
    )
    transcribe.add_argument(
        "--language",
        default=None,
        help="ISO-639-1 language code, or 'auto' to detect (default: auto)",
    )
    transcribe.add_argument(
        "--task",
        choices=("transcribe", "translate"),
        default="transcribe",
        help="Whisper task; 'translate' writes English subtitles",
    )
    transcribe.add_argument(
        "--device",
        default="auto",
        help="auto, cpu, or cuda (default: auto)",
    )
    transcribe.add_argument(
        "--compute-type",
        default="auto",
        help="int8, float16, float32, ... (default: auto per device)",
    )
    transcribe.add_argument("--beam-size", type=int, default=5, help="beam search width")
    transcribe.add_argument(
        "--no-vad",
        dest="vad_filter",
        action="store_false",
        help="disable voice activity detection",
    )
    transcribe.add_argument("--initial-prompt", default=None, help="hint text for the model")
    transcribe.add_argument(
        "--max-chars",
        type=int,
        default=84,
        help="maximum characters per cue (default: 84)",
    )
    transcribe.add_argument(
        "--max-duration",
        type=float,
        default=7.0,
        help="maximum cue duration in seconds (default: 7)",
    )
    transcribe.add_argument(
        "--no-merge",
        dest="merge",
        action="store_false",
        help="do not merge short adjacent cues",
    )
    transcribe.add_argument(
        "--translate",
        metavar="LANG",
        default=None,
        help=(
            "translate cues to LANG after transcription (needs nexsub[translate]); "
            "files get a .LANG suffix"
        ),
    )
    transcribe.add_argument(
        "--burn",
        action="store_true",
        help="burn subtitles into the input video with ffmpeg",
    )
    transcribe.add_argument("--font-size", type=int, default=None, help="burn-in font size")
    transcribe.add_argument("-q", "--quiet", action="store_true", help="hide progress output")
    transcribe.add_argument("-v", "--verbose", action="store_true", help="debug logging")

    info = subparsers.add_parser("info", help="Show runtime, device, and dependency information")
    info.add_argument("--json", action="store_true", help="print machine-readable JSON")

    return parser


def _print_info(as_json: bool) -> None:
    info = runtime_info()
    if as_json:
        print(json.dumps(info, indent=2))
        return
    rows = [
        ("nexsub", __version__),
        ("Runtime", info["runtime"]),
        ("Colab", "yes" if info["colab"] else "no"),
        ("Container", "yes" if info["container"] else "no"),
        ("Python", info["python"]),
        ("Platform", info["platform"]),
        ("CUDA devices", info["cuda_devices"]),
        ("CUDA libs", f"{len(info['cuda_library_dirs'])} dir(s)"),
        ("ffmpeg", "yes" if info["ffmpeg"] else "no"),
        ("faster-whisper", info["faster_whisper"] or "not installed"),
        ("PyAV", info["av"] or "not installed"),
        ("Output dir", info["output_dir"]),
    ]
    for label, value in rows:
        print(f"{label + ':':<15} {value}")


def _parse_formats(raw: str) -> list[str]:
    formats: list[str] = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        fmt = normalise_format(item)
        if fmt not in formats:
            formats.append(fmt)
    if not formats:
        raise ValueError("No output format given.")
    return formats


def _run_transcribe(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    source = Path(args.input).expanduser()
    if not source.exists():
        parser.error(f"input file not found: {source}")

    try:
        formats = _parse_formats(args.formats)
    except ValueError as exc:
        parser.error(str(exc))

    if args.output_dir:
        output_dir = Path(args.output_dir).expanduser()
    elif os.environ.get("NEXSUB_OUTPUT_DIR", "").strip():
        output_dir = default_output_dir()
    else:
        output_dir = source.parent
    language = None if (args.language or "").lower() in {"", "auto"} else args.language
    progress = _ProgressPrinter(enabled=not args.quiet)

    try:
        segmentation = SegmentationConfig(
            max_chars=args.max_chars,
            max_duration=args.max_duration,
            merge=args.merge,
        )
        result = generate(
            source,
            output_dir=output_dir,
            formats=formats,
            translate_to=args.translate,
            burn=args.burn,
            burn_options={"font_size": args.font_size} if args.font_size is not None else None,
            model=args.model,
            language=language,
            task=args.task,
            device=args.device,
            compute_type=args.compute_type,
            beam_size=args.beam_size,
            vad_filter=args.vad_filter,
            initial_prompt=args.initial_prompt,
            segmentation=segmentation,
            on_progress=progress,
        )
    except KeyboardInterrupt:
        progress.finish()
        print("Cancelled.", file=sys.stderr)
        return 130
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        progress.finish()
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        progress.finish()

    for path in result.files.values():
        print(path)
    if result.burned_video is not None:
        print(result.burned_video)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if getattr(args, "verbose", False) else logging.WARNING,
        format="%(levelname)s: %(message)s",
    )
    if args.command == "info":
        try:
            _print_info(args.json)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        return 0
    return _run_transcribe(args, parser)
