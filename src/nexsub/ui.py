"""Optional Gradio web UI, launched with ``nexsub-ui``.

Gradio is imported lazily so the CLI and Python API work without the ``ui``
extra installed. Colab is only special-cased through :mod:`nexsub.env`.
"""

from __future__ import annotations

import argparse
import inspect
import os
import sys
from typing import Any

from . import env
from .__about__ import __version__
from .api import generate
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
        downloads = [str(path) for path in result.files.values()]
        if result.burned_video is not None:
            downloads.append(str(result.burned_video))
        preview = to_srt(result.transcript)
        if len(preview) > 20_000:
            preview = preview[:20_000] + "\n… preview truncated"
        transcript = result.transcript
        warning = (transcript.metadata or {}).get("device_warning")
        status = ""
        if warning:
            status += f"Warning: {warning}\n"
        status += (
            f"Language: {transcript.language or 'unknown'} | "
            f"Cues: {len(transcript)} | "
            f"Duration: {transcript.duration or 0:.1f}s\n" + "\n".join(downloads)
        )
        return downloads, preview, status

    with gr.Blocks(**blocks_options) as demo:
        gr.Markdown("# nexsub\nSubtitles with faster-whisper, on Colab, your laptop, or a server.")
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
                downloads = gr.File(label="Downloads", file_count="multiple")
                preview = gr.Textbox(**preview_options)
                status = gr.Textbox(label="Status", lines=4, interactive=False)

        submit.click(
            run,
            inputs=[media, model, language, task, translate_to, formats, burn, output_dir],
            outputs=[downloads, preview, status],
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
