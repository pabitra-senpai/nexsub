"""CLI entry point for the premium ``nexsub-web`` interface."""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import threading
import webbrowser

from .. import __version__, env
from .config import configure

# Keep the tunnel process alive after a notebook cell returns.
_active_tunnel: object | None = None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nexsub-web",
        description="Launch the premium nexsub web interface (requires the 'web' extra).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="port (default: 8000)")
    parser.add_argument(
        "--share", action="store_true", help="create a public Cloudflare tunnel URL"
    )
    parser.add_argument("--model", default="small", help="default Whisper model (default: small)")
    parser.add_argument("--device", default="auto", help="default device: auto, cpu or cuda")
    parser.add_argument("--workers", type=int, default=1, help="parallel transcription workers")
    parser.add_argument("--jobs-dir", default=None, help="folder for job uploads and outputs")
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    parser.add_argument("--version", action="version", version=f"nexsub-web {__version__}")
    return parser


def _serve(app: object, host: str, port: int) -> None:
    """Run uvicorn in a fresh event loop (safe from a notebook cell)."""
    import uvicorn

    uvicorn.run(app, host=host, port=port, log_level="info")


def _launch_colab(app: object, host: str, port: int) -> None:
    """Serve in a daemon thread so the notebook cell returns immediately.

    uvicorn cannot run inside Colab's already-running asyncio loop; a thread
    with its own loop is reliable and leaves the notebook responsive.
    """
    thread = threading.Thread(
        target=_serve, args=(app, host, port), name="nexsub-web-server", daemon=True
    )
    thread.start()
    print("nexsub-web is running in the background (this cell will not block).", flush=True)
    print("It stops when this Colab kernel is restarted.", flush=True)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if importlib.util.find_spec("uvicorn") is None:
        print(
            "error: the web UI needs the 'web' extra. Install it with "
            '`pip install "nexsub[web]"`.',
            file=sys.stderr,
        )
        return 1

    configure(
        default_model=args.model,
        default_device=args.device,
        workers=args.workers,
        jobs_dir=args.jobs_dir,
    )
    from .app import create_app

    colab = env.is_colab()
    host = "0.0.0.0" if args.share or colab else args.host
    no_browser = args.no_browser or colab or args.share

    if args.share and not (os.environ.get("NEXSUB_UI_AUTH") or "").strip():
        print(
            "\n  !! WARNING: --share creates a PUBLIC link with NO PASSWORD.\n"
            "     Anyone with the URL can upload files and read transcripts.\n"
            "     Set NEXSUB_UI_AUTH='user:password' before sharing.\n",
            file=sys.stderr,
            flush=True,
        )

    from . import tunnel

    handle: tunnel.TunnelHandle | None = None
    global _active_tunnel
    try:
        if args.share:
            handle = tunnel.start(host, args.port)
            _active_tunnel = handle  # keep the tunnel process alive in a notebook
            print(f"nexsub-web public URL: {handle.url}", flush=True)
        local_url = f"http://127.0.0.1:{args.port}"
        print(f"nexsub-web running at {local_url}", flush=True)
        if not no_browser:
            webbrowser.open(local_url)
        app = create_app()
        if colab:
            _launch_colab(app, host, args.port)
            return 0
        _serve(app, host, args.port)
    except tunnel.TunnelError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        if handle is not None and not colab:
            handle.stop()
    return 0
