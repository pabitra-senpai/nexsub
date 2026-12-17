"""Optional Gradio web UI, launched with ``nexsub-ui``.

Gradio is imported lazily so the CLI and Python API work without the ``ui``
extra installed. Colab is only special-cased through :mod:`nexsub.env`.
"""

from __future__ import annotations

import argparse
import inspect
import os
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

from . import env
from .__about__ import __version__
from .api import GenerationResult, generate
from .core.formats import to_srt


def _require_gradio():
    try:
        import gradio as gr
    except ImportError as exc:
        raise ImportError(
            "The web UI needs the optional 'ui' extra. Install it with "
            '`pip install "nexsub[ui]"`.'
        ) from exc
    return gr


def _supports(callable_or_class: Any, parameter: str) -> bool:
    """True when a Gradio object accepts ``parameter`` (version-agnostic)."""
    try:
        return parameter in inspect.signature(callable_or_class).parameters
    except (TypeError, ValueError):
        return False


def _device_summary() -> str:
    info = env.runtime_info()
    cuda_devices = info["cuda_devices"]
    if cuda_devices and info["cuda_library_dirs"]:
        device = f"{cuda_devices} CUDA device(s) — GPU mode"
    elif cuda_devices:
        device = f"{cuda_devices} CUDA device(s), but no CUDA libraries were found — CPU fallback"
    else:
        device = "no CUDA device — CPU int8 mode"
    return f"Runtime: **{info['runtime']}** &nbsp;|&nbsp; {device} &nbsp;|&nbsp; ffmpeg: {'yes' if info['ffmpeg'] else 'no'}"


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


_STAGING_PREFIX = "nexsub_ui_"
# Staged files are linked from the page, so they must outlive the run; old
# folders are swept on a later run rather than deleted right away.
_STAGING_TTL_SECONDS = 6 * 60 * 60


def _cleanup_stale_staging(max_age: float = _STAGING_TTL_SECONDS) -> list[Path]:
    """Delete staging folders older than ``max_age`` seconds.

    Without this every run leaves a copy of its outputs (including any burned
    video) in the temp directory for the life of the server. Recent folders
    are kept so download links on an open page keep working. Never raises.
    """
    root = Path(tempfile.gettempdir())
    cutoff = time.time() - max_age
    removed: list[Path] = []
    for folder in sorted(root.glob(f"{_STAGING_PREFIX}*")):
        try:
            if folder.is_dir() and folder.stat().st_mtime < cutoff:
                shutil.rmtree(folder)
                removed.append(folder)
        except OSError:
            continue
    return removed


def _stage_outputs(result: GenerationResult, stem: str) -> tuple[list[str], str]:
    """Copy generated files into a fresh folder and zip the subtitle files.

    Downloads are served from this private folder instead of the caller's
    output directory, so every link points at a file that exists, has a
    readable name, and is reachable even when the output directory is
    relative, read-only, or outside Gradio's allowed paths (share links).
    Folders from earlier runs are swept once they are older than
    :data:`_STAGING_TTL_SECONDS`.
    """
    produced = [Path(path) for path in result.files.values()]
    if result.burned_video is not None:
        produced.append(Path(result.burned_video))

    _cleanup_stale_staging()
    folder = Path(tempfile.mkdtemp(prefix=_STAGING_PREFIX))
    staged: list[str] = []
    for src in produced:
        target = folder / src.name
        counter = 1
        while target.exists():
            target = folder / f"{src.stem}_{counter}{src.suffix}"
            counter += 1
        shutil.copy2(src, target)
        staged.append(str(target))

    # The ZIP holds the subtitle/text files only: re-zipping a burned video
    # would duplicate a large, already-compressed file for no gain.
    zip_path = folder / f"{stem}_subtitles.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in staged:
            path = Path(item)
            if path.suffix.lower() in {".mp4", ".mkv", ".mov", ".webm"}:
                continue
            archive.write(path, path.name)
    return staged, str(zip_path)


# Compact version of assets/nexsub-logo.svg, inlined so the UI can show it
# without serving a file from disk.
_BANNER_HTML = """
<div style="margin:2px 0 4px 0">
<svg viewBox="0 0 840 280" width="100%" style="max-width:720px;height:auto;display:block"
     xmlns="http://www.w3.org/2000/svg" role="img" aria-label="nexsub">
  <defs>
    <linearGradient id="nx-bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0b1120"/><stop offset="1" stop-color="#131f3a"/>
    </linearGradient>
    <linearGradient id="nx-text" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#818cf8"/><stop offset="0.5" stop-color="#22d3ee"/>
      <stop offset="1" stop-color="#34d399"/>
    </linearGradient>
    <linearGradient id="nx-badge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#6366f1"/><stop offset="1" stop-color="#06b6d4"/>
    </linearGradient>
    <radialGradient id="nx-blob-a" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#22d3ee"/><stop offset="1" stop-color="#22d3ee" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="nx-blob-b" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#34d399"/><stop offset="1" stop-color="#34d399" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="840" height="280" rx="28" fill="url(#nx-bg)"/>
  <rect x="1" y="1" width="838" height="278" rx="27" fill="none" stroke="#1e293b" stroke-width="2"/>
  <circle cx="770" cy="30" r="150" fill="url(#nx-blob-a)" opacity="0.28"/>
  <circle cx="70" cy="260" r="130" fill="url(#nx-blob-b)" opacity="0.20"/>
  <rect x="56" y="72" width="136" height="136" rx="34" fill="url(#nx-badge)"/>
  <rect x="56" y="72" width="136" height="136" rx="34" fill="none" stroke="#ffffff" stroke-opacity="0.25" stroke-width="2"/>
  <g fill="#ffffff">
    <rect x="85" y="116" width="12" height="48" rx="6"/>
    <rect x="107" y="102" width="12" height="76" rx="6"/>
    <rect x="129" y="110" width="12" height="60" rx="6"/>
    <rect x="151" y="122" width="12" height="36" rx="6"/>
  </g>
  <text x="232" y="152" font-family="'Segoe UI', -apple-system, Helvetica, Arial, sans-serif"
        font-size="96" font-weight="800" letter-spacing="-3" fill="url(#nx-text)">nexsub</text>
  <rect x="234" y="176" width="252" height="18" rx="9" fill="#e2e8f0" opacity="0.92"/>
  <rect x="234" y="204" width="168" height="18" rx="9" fill="#64748b" opacity="0.85"/>
  <text x="792" y="70" text-anchor="end" font-family="'Segoe UI', -apple-system, Helvetica, Arial, sans-serif"
        font-size="24" font-weight="700" fill="#38bdf8" letter-spacing="1">SRT · VTT · TXT · JSON</text>
  <text x="792" y="102" text-anchor="end" font-family="'Segoe UI', -apple-system, Helvetica, Arial, sans-serif"
        font-size="18" font-weight="500" fill="#64748b">powered by faster-whisper</text>
</svg>
</div>
"""

_GUIDE_MD = """
### What each control does

| Control | What it does |
| --- | --- |
| **Audio or video** | Upload an `.mp4`, `.mkv`, `.mp3`, `.wav`, `.m4a`, … file. Everything is processed locally — nothing is uploaded anywhere. |
| **Model** | Accuracy vs. speed: `tiny`/`base` = fast drafts, `small` = balanced default, `medium`/`large-v3` = best accuracy, slower. |
| **Language** | Language of the speech: `en`, `bn`, `hi`, … or `auto` to detect it automatically. |
| **Task** | **Transcribe** writes subtitles in the same language. **Translate to English** uses Whisper's built-in translation (English output only). |
| **Translate subtitles to** | Optional: translates every cue into another language (`bn`, `hi`, `en`, …) *without* shifting the timings. Needs the `translate` extra. Translated files get a language suffix, e.g. `talk.bn.srt`. |
| **Output formats** | Pick one or more of `srt`, `vtt`, `txt`, `json`. Several can be generated in a single run. |
| **Burn subtitles** | Renders the subtitles into a copy of the video with ffmpeg (video inputs only; requires ffmpeg installed). |
| **Output folder** | Where the files are written. Empty = `nexsub_outputs`, or whatever `NEXSUB_OUTPUT_DIR` points to. |
| **Generate subtitles** | Starts the run. The progress bar reports model loading → transcription → writing. |
| **Downloads / ZIP** | Download files one by one, or grab a single **ZIP** with every subtitle file from the run. |

**How a run flows:** upload → engine (faster-whisper) → cue clean-up
(merge/split/repair) → optional translation → your files → optional burn-in.

> **First run** downloads the selected model from Hugging Face (tens of MB to
> ~1.5 GB) and reuses the cache afterwards. **No NVIDIA GPU?** nexsub
> automatically falls back to CPU `int8` — accurate but slower. The banner at
> the top shows which runtime and device were detected.
"""

_EXAMPLES_MD = """
### Recipes — what to set for common goals

| I want… | In this UI | Same thing in the CLI |
| --- | --- | --- |
| Quick SRT for a video | Upload → **Generate** | `nexsub transcribe talk.mp4` |
| Captions for a web player | Formats: `srt` + `vtt` | `nexsub transcribe talk.mp4 -f srt,vtt` |
| Bengali subtitles | Translate to: `bn` | `nexsub transcribe talk.mp4 --translate bn` |
| Plain-text transcript | Formats: `txt` | `nexsub transcribe talk.mp4 -f txt` |
| English subtitles from a Hindi video | Task: **Translate to English** | `nexsub transcribe talk.mp4 --task translate` |
| Subtitles hard-coded into the video | Burn: ✓ (video only) | `nexsub transcribe talk.mp4 --burn` |
| Fewer mistakes on tricky audio | Model: `medium` or `large-v3` | `nexsub transcribe talk.mp4 --model medium` |
| Faster draft to edit later | Model: `tiny`, formats: `txt` | `nexsub transcribe talk.mp4 --model tiny -f txt` |

Full documentation, Docker/Colab guides, and the Python API:
[github.com/pabitra-senpai/nexsub](https://github.com/pabitra-senpai/nexsub)
"""


def _zip_button(gr: Any) -> Any:
    """One-click download for everything a run produced."""
    button_cls = getattr(gr, "DownloadButton", None)
    if button_cls is not None:
        return button_cls(label="⬇ Download all subtitle files (ZIP)", visible=False)
    return gr.File(label="Downloads — ZIP", visible=False)


def _update(gr: Any, **kwargs: Any) -> Any:
    """``gr.update`` across Gradio versions (4/5/6)."""
    updater = getattr(gr, "update", None)
    if updater is not None:
        return updater(**kwargs)
    return kwargs


def build_ui():
    """Build and return the Gradio app (requires the ``ui`` extra)."""
    gr = _require_gradio()
    theme = gr.themes.Soft()
    blocks_options: dict[str, Any] = {"title": "nexsub"}
    if _supports(gr.Blocks, "theme"):
        # Gradio 4/5 accepts theme on Blocks; Gradio 6 moved it to launch().
        blocks_options["theme"] = theme

    preview_options: dict[str, Any] = {
        "label": "SRT preview",
        "lines": 18,
        "max_lines": 30,
    }
    if _supports(gr.Textbox, "show_copy_button"):
        preview_options["show_copy_button"] = True
    elif _supports(gr.Textbox, "buttons"):
        # Gradio 6 replaced show_copy_button with buttons=["copy"].
        preview_options["buttons"] = ["copy"]

    def run(
        media: str | None,
        model: str,
        language: str,
        task: str,
        translate_to: str,
        formats: list[str],
        burn: bool,
        output_dir: str,
        progress=gr.Progress(),  # noqa: B008
    ):
        if not media:
            raise gr.Error("Upload an audio or video file first.")
        if not formats:
            raise gr.Error("Choose at least one subtitle format.")
        language = (language or "").strip().lower()
        if language in {"", "auto"}:
            language = None
        translate_to = (translate_to or "").strip() or None
        output_dir = (output_dir or "").strip() or None

        def on_progress(fraction: float, message: str) -> None:
            progress(min(max(fraction, 0.0), 0.99), desc=message)

        progress(0.0, desc="Loading model…")
        try:
            result = generate(
                media,
                output_dir=output_dir,
                formats=formats,
                translate_to=translate_to,
                burn=burn,
                model=model,
                language=language,
                task=task,
                on_progress=on_progress,
            )
        except Exception as exc:  # surfaced in the UI instead of a traceback
            raise gr.Error(str(exc)) from exc

        progress(1.0, desc="Done")

        # Stage the outputs so downloads always resolve to real files with
        # readable names, then bundle the subtitle files into one ZIP.
        staged, zip_path = _stage_outputs(result, Path(media).stem)
        preview = to_srt(result.transcript)
        if len(preview) > 20_000:
            preview = preview[:20_000] + "\n… preview truncated"
        transcript = result.transcript
        warning = (transcript.metadata or {}).get("device_warning")
        status = ""
        if warning:
            status += f"Warning: {warning}\n"
        listing = "\n".join(
            f"  {Path(path).name} ({_human_size(Path(path).stat().st_size)})" for path in staged
        )
        status += (
            f"Language: {transcript.language or 'unknown'} | "
            f"Cues: {len(transcript)} | "
            f"Duration: {transcript.duration or 0:.1f}s\n"
            f"Files written:\n{listing}\n"
            f"ZIP: {Path(zip_path).name} (subtitles only)"
        )
        return staged, _update(gr, value=zip_path, visible=True), preview, status

    with gr.Blocks(**blocks_options) as demo:
        gr.HTML(_BANNER_HTML)
        gr.Markdown(
            "Subtitles from audio and video with faster-whisper — on Colab, your "
            "laptop, or a server. **Scroll down for the guide and examples.**"
        )
        gr.Markdown(_device_summary())
        with gr.Row():
            with gr.Column(scale=5):
                media = gr.File(
                    label="Audio or video",
                    file_types=["audio", "video"],
                    type="filepath",
                )
                model = gr.Dropdown(
                    choices=[
                        "tiny",
                        "base",
                        "small",
                        "medium",
                        "large-v3",
                        "large-v2",
                        "distil-large-v3",
                    ],
                    value="small",
                    label="Model",
                    allow_custom_value=True,
                    info="Larger models are slower but more accurate.",
                )
                with gr.Row():
                    language = gr.Textbox(
                        value="auto",
                        label="Language",
                        info="ISO code (en, bn, hi…) or auto",
                    )
                    task = gr.Dropdown(
                        choices=[
                            ("Transcribe", "transcribe"),
                            ("Translate to English (Whisper)", "translate"),
                        ],
                        value="transcribe",
                        label="Task",
                    )
                translate_to = gr.Textbox(
                    label="Translate subtitles to (optional)",
                    placeholder="e.g. bn, en, hi — requires nexsub[translate]",
                )
                formats = gr.CheckboxGroup(
                    choices=["srt", "vtt", "txt", "json"],
                    value=["srt"],
                    label="Output formats",
                )
                burn = gr.Checkbox(
                    label="Burn subtitles into the video (ffmpeg, video only)",
                    value=False,
                )
                output_dir = gr.Textbox(
                    label="Output folder (optional)",
                    placeholder="Defaults to NEXSUB_OUTPUT_DIR or ./nexsub_outputs",
                )
                submit = gr.Button("Generate subtitles", variant="primary")
            with gr.Column(scale=7):
                downloads = gr.File(
                    label="Downloads — individual files",
                    file_count="multiple",
                )
                zip_button = _zip_button(gr)
                preview = gr.Textbox(**preview_options)
                status = gr.Textbox(label="Status", lines=6, interactive=False)

        with gr.Row():
            with gr.Accordion("📖 Guide — what each control does", open=True):
                gr.Markdown(_GUIDE_MD)
            with gr.Accordion("💡 Examples — recipes to try", open=True):
                gr.Markdown(_EXAMPLES_MD)

        submit.click(
            run,
            inputs=[media, model, language, task, translate_to, formats, burn, output_dir],
            outputs=[downloads, zip_button, preview, status],
        )
    demo._nexsub_theme = theme
    return demo


def parse_auth(value: str | None) -> tuple[str, str] | None:
    """Parse ``USER:PASSWORD`` for Gradio's basic auth."""
    if not value:
        return None
    if ":" not in value:
        raise ValueError("--auth must use the form USER:PASSWORD")
    username, password = value.split(":", 1)
    if not username or not password:
        raise ValueError("--auth requires a non-empty username and password")
    return username, password


def launch(
    *,
    host: str = "127.0.0.1",
    port: int = 7860,
    share: bool = False,
    auth: tuple[str, str] | None = None,
    open_browser: bool = True,
    prevent_thread_lock: bool | None = None,
) -> Any:
    """Launch the web UI. Used by ``nexsub-ui`` and the Colab notebook."""
    gr = _require_gradio()
    demo = build_ui()
    demo.queue()
    if prevent_thread_lock is None:
        # In Colab the cell should return so users can keep working.
        prevent_thread_lock = env.is_colab()
    launch_options: dict[str, Any] = {
        "server_name": host,
        "server_port": port,
        "share": share,
        "auth": auth,
        "inbrowser": open_browser,
        "prevent_thread_lock": prevent_thread_lock,
        "show_error": True,
    }
    theme = getattr(demo, "_nexsub_theme", None)
    if theme is not None and not _supports(gr.Blocks, "theme") and _supports(demo.launch, "theme"):
        # Gradio 6 expects the theme at launch time instead of on Blocks.
        launch_options["theme"] = theme
    app, local_url, share_url = demo.launch(**launch_options)
    if prevent_thread_lock:
        print(f"nexsub UI: {share_url or local_url}")
    return app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="nexsub-ui",
        description="Launch the nexsub web UI (requires the 'ui' extra).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="bind address")
    parser.add_argument("--port", type=int, default=7860, help="port (default: 7860)")
    parser.add_argument("--share", action="store_true", help="create a public share link")
    parser.add_argument(
        "--auth",
        metavar="USER:PASSWORD",
        default=os.environ.get("NEXSUB_UI_AUTH"),
        help="require a username and password (or set NEXSUB_UI_AUTH)",
    )
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    parser.add_argument("--version", action="version", version=f"nexsub {__version__}")
    args = parser.parse_args(argv)

    try:
        auth = parse_auth(args.auth)
    except ValueError as exc:
        parser.error(str(exc))

    try:
        launch(
            host=args.host,
            port=args.port,
            share=args.share,
            auth=auth,
            open_browser=not args.no_browser,
            prevent_thread_lock=False,
        )
    except (ImportError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0
