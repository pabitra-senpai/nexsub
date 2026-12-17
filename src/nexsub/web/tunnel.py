"""Cloudflare quick tunnel for ``nexsub-web --share``."""

from __future__ import annotations

import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import threading
import urllib.request
from concurrent.futures import Future
from pathlib import Path

_URL_PATTERN = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
_RELEASE_URL = (
    "https://github.com/cloudflare/cloudflared/releases/latest/download/{asset}"
)


def parse_tunnel_url(line: str) -> str | None:
    """Return the quick-tunnel URL printed by cloudflared, if present."""
    match = _URL_PATTERN.search(line)
    return match.group(0) if match else None


class TunnelError(RuntimeError):
    pass


def _asset_name() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if machine in {"x86_64", "amd64"}:
        arch = "amd64"
    elif machine in {"aarch64", "arm64"}:
        arch = "arm64"
    else:
        raise TunnelError(
            f"No cloudflared build for {system}/{machine}; install cloudflared manually "
            "from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/"
        )
    if system == "linux":
        return f"cloudflared-linux-{arch}"
    if system == "darwin":
        return f"cloudflared-darwin-{arch}.tgz"
    if system == "windows":
        return "cloudflared-windows-amd64.exe"
    raise TunnelError(f"Unsupported platform {system}; install cloudflared manually")


def _cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    suffix = ".exe" if platform.system() == "windows" else ""
    return Path(base) / "nexsub" / "bin" / f"cloudflared{suffix}"


def find_or_download() -> Path:
    """Return a usable cloudflared binary, downloading it into the cache if needed."""
    found = shutil.which("cloudflared")
    if found:
        return Path(found)
    target = _cache_path()
    if target.is_file() and os.access(target, os.X_OK):
        return target
    asset = _asset_name()
    url = _RELEASE_URL.format(asset=asset)
    print(f"nexsub-web: downloading cloudflared from {url}", file=sys.stderr, flush=True)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if asset.endswith(".tgz"):
            # macOS releases ship as a tarball containing the binary.
            archive = target.parent / "cloudflared.tgz"
            urllib.request.urlretrieve(url, archive)
            with tarfile.open(archive) as bundle:
                member = next(item for item in bundle.getmembers() if item.name.endswith("cloudflared"))
                source = bundle.extractfile(member)
                if source is None:
                    raise TunnelError("cloudflared archive is missing its binary")
                with target.open("wb") as handle:
                    shutil.copyfileobj(source, handle)
            archive.unlink(missing_ok=True)
        else:
            urllib.request.urlretrieve(url, target)
        target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except Exception as exc:  # network, proxy or permission failure
        raise TunnelError(
            "Could not download cloudflared automatically. Install it manually "
            "(https://developers.cloudflare.com/cloudflare-one/connections/"
            f"connect-networks/) and put it on PATH. Original error: {exc}"
        ) from exc
    return target


class TunnelHandle:
    def __init__(self, process: subprocess.Popen[str], url: str) -> None:
        self.process = process
        self.url = url

    def stop(self) -> None:
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()


def start(host: str, port: int, *, timeout: float = 45.0) -> TunnelHandle:
    """Start a tunnel to the local server and return its public HTTPS URL."""
    binary = find_or_download()
    target = f"http://127.0.0.1:{port}" if host in {"0.0.0.0", "::"} else f"http://{host}:{port}"
    process = subprocess.Popen(
        [str(binary), "tunnel", "--url", target],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    url: Future[str] = Future()

    def read_output() -> None:
        assert process.stdout is not None
        try:
            for line in process.stdout:
                if not url.done():
                    found = parse_tunnel_url(line)
                    if found:
                        url.set_result(found)
        finally:
            if not url.done():
                url.set_exception(TunnelError("cloudflared exited before printing a URL"))

    threading.Thread(target=read_output, name="nexsub-web-tunnel", daemon=True).start()
    try:
        public_url = url.result(timeout=timeout)
    except Exception as exc:
        process.terminate()
        if isinstance(exc, TunnelError):
            raise
        raise TunnelError(
            f"Timed out waiting for a cloudflared URL after {timeout:.0f}s. "
            "Check your network connection and try again."
        ) from exc
    return TunnelHandle(process, public_url)
