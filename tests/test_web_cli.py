"""CLI behaviour tests, including the Colab background-launch path."""

from __future__ import annotations

import pytest

from nexsub.web import cli, tunnel


def test_colab_launch_prints_public_url_and_returns(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    monkeypatch.setenv("COLAB_RELEASE_TAG", "colab-python3")
    monkeypatch.setenv("NEXSUB_UI_AUTH", "user:password")
    calls: dict[str, object] = {}

    class FakeHandle:
        url = "https://demo.trycloudflare.com"

        def stop(self) -> None:
            calls["stopped"] = True

    def fake_start(host: str, port: int, **kwargs: object) -> FakeHandle:
        calls["tunnel"] = (host, port)
        return FakeHandle()

    def fake_serve(app: object, host: str, port: int) -> None:
        calls["served"] = (host, port)

    monkeypatch.setattr(tunnel, "start", fake_start)
    monkeypatch.setattr(cli, "_serve", fake_serve)

    assert cli.main(["--share", "--no-browser"]) == 0
    output = capsys.readouterr().out
    assert "nexsub-web public URL: https://demo.trycloudflare.com" in output
    assert calls["tunnel"] == ("0.0.0.0", 8000)
    assert calls["served"] == ("0.0.0.0", 8000)
    assert "stopped" not in calls  # tunnel must stay alive after the cell returns
