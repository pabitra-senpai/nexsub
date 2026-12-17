"""Tests for the Cloudflare share-tunnel helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

from nexsub.web import tunnel


def test_parses_trycloudflare_url_from_cloudflared_output() -> None:
    line = (
        "INF +--------------------------------------------------------------------------------------------+\n"
        "INF |  Your quick Tunnel has been created! Visit it at (it may take some time to be reachable):  |\n"
        "INF |  https://calm-lake-1234.trycloudflare.com                                                     |\n"
    )
    assert tunnel.parse_tunnel_url(line) == "https://calm-lake-1234.trycloudflare.com"


def test_ignores_unrelated_lines() -> None:
    assert tunnel.parse_tunnel_url("INF Tunnel credentials written to /tmp/cert.pem") is None
    assert tunnel.parse_tunnel_url("https://example.com/not-a-tunnel") is None
    assert tunnel.parse_tunnel_url("") is None


def test_download_url_has_no_double_prefix(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: dict[str, str] = {}

    def fake_retrieve(url: str, filename: str) -> None:
        seen["url"] = url
        Path(filename).write_bytes(b"binary")

    monkeypatch.setattr(tunnel.shutil, "which", lambda name: None)
    monkeypatch.setattr(tunnel, "_cache_path", lambda: tmp_path / "cloudflared")
    monkeypatch.setattr(tunnel.platform, "system", lambda: "Linux")
    monkeypatch.setattr(tunnel.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(tunnel.urllib.request, "urlretrieve", fake_retrieve)

    path = tunnel.find_or_download()
    assert seen["url"] == (
        "https://github.com/cloudflare/cloudflared/releases/latest/download/"
        "cloudflared-linux-amd64"
    )
    assert path.name == "cloudflared"


def test_asset_name_for_common_platforms(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tunnel.platform, "system", lambda: "Linux")
    monkeypatch.setattr(tunnel.platform, "machine", lambda: "x86_64")
    assert tunnel._asset_name() == "cloudflared-linux-amd64"
    monkeypatch.setattr(tunnel.platform, "machine", lambda: "aarch64")
    assert tunnel._asset_name() == "cloudflared-linux-arm64"
    monkeypatch.setattr(tunnel.platform, "system", lambda: "Darwin")
    assert tunnel._asset_name() == "cloudflared-darwin-arm64.tgz"
    monkeypatch.setattr(tunnel.platform, "machine", lambda: "mips")
    with pytest.raises(tunnel.TunnelError, match="No cloudflared build"):
        tunnel._asset_name()


def test_find_or_download_uses_existing_binary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tunnel.shutil, "which", lambda name: "/usr/local/bin/cloudflared")
    assert tunnel.find_or_download() == Path("/usr/local/bin/cloudflared")


def test_start_returns_public_url(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeProcess:
        def __init__(self) -> None:
            self.stdout = iter(
                [
                    "INF Tunnel credentials written to /tmp/cert.pem\n",
                    "INF |  https://quick-demo.trycloudflare.com  |\n",
                ]
            )
            self.terminated = False

        def poll(self) -> None:
            return None

        def terminate(self) -> None:
            self.terminated = True

        def wait(self, timeout: float | None = None) -> int:
            return 0

        def kill(self) -> None:
            pass

    process = FakeProcess()
    monkeypatch.setattr(tunnel, "find_or_download", lambda: Path("/fake/cloudflared"))
    monkeypatch.setattr(tunnel.subprocess, "Popen", lambda *args, **kwargs: process)

    handle = tunnel.start("127.0.0.1", 8000, timeout=2)
    assert handle.url == "https://quick-demo.trycloudflare.com"
    handle.stop()
    assert process.terminated
