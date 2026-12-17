"""Tests for the FastAPI web interface (transcription is mocked)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("fastapi.testclient")

from fastapi.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from nexsub import __version__  # noqa: E402
from nexsub.api import GenerationResult  # noqa: E402
from nexsub.core.models import Segment, Transcript  # noqa: E402
from nexsub.web import (  # noqa: E402
    create_app,  # noqa: E402
    security,
)
from nexsub.web import store as store_module  # noqa: E402
from nexsub.web.config import WebConfig  # noqa: E402


def _fake_generate(media: str | Path, **kwargs: Any) -> GenerationResult:
    output = Path(kwargs["output_dir"])
    segment = Segment(0.0, 1.0, "hello world", id=1)
    kwargs["on_progress"](0.5, "Halfway")
    kwargs["on_segment"](segment)
    contents = {
        "srt": "1\n00:00:00,000 --> 00:00:01,000\nhello world\n",
        "vtt": "WEBVTT\n\n1\n00:00:00.000 --> 00:00:01.000\nhello world\n",
        "json": '{"segments": [{"text": "hello world"}]}\n',
        "txt": "hello world\n",
    }
    files: dict[str, Path] = {}
    for fmt in kwargs["formats"]:
        path = output / f"talk.{fmt}"
        path.write_text(contents[fmt], encoding="utf-8")
        files[fmt] = path
    return GenerationResult(
        transcript=Transcript([segment], language="en", duration=1.0, source=str(media)),
        files=files,
    )


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXSUB_UI_AUTH", raising=False)
    security._rate.clear()
    settings = WebConfig(jobs_dir=tmp_path / "jobs", max_upload_mb=1, workers=1)
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def _wait_done(client: TestClient, job_id: str) -> dict[str, Any]:
    for _ in range(300):
        data = client.get(f"/api/jobs/{job_id}").json()
        if data["status"] in {"done", "error"}:
            return data
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def test_upload_status_and_download(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(store_module.api, "generate", _fake_generate)
    response = client.post(
        "/api/jobs",
        files={"file": ("talk.mp4", b"not-really-video", "video/mp4")},
        data={"formats": "srt,json", "model": "tiny", "language": "en"},
    )
    assert response.status_code == 202
    job_id = response.json()["job_id"]

    data = _wait_done(client, job_id)
    assert data["status"] == "done"
    assert data["progress"] == 1.0
    assert data["language"] == "en"
    assert data["duration"] == 1.0
    assert set(data["files"]) == {"srt", "json"}
    assert data["segments"][0]["text"] == "hello world"
    assert data["options"]["model"] == "tiny"
    assert data["options"]["filename"] == "talk.mp4"

    srt = client.get(f"/api/jobs/{job_id}/download", params={"format": "srt"})
    assert srt.status_code == 200
    assert "hello world" in srt.text
    media = client.get(f"/api/jobs/{job_id}/media")
    assert media.status_code == 200
    assert media.content == b"not-really-video"
    assert client.get(
        f"/api/jobs/{job_id}/download", params={"format": "vtt"}
    ).status_code == 404
    assert client.get(
        f"/api/jobs/{job_id}/download", params={"format": "exe"}
    ).status_code == 400


def test_websocket_streams_progress_and_segments(client: TestClient, monkeypatch) -> None:
    def slow_generate(media: str | Path, **kwargs: Any) -> GenerationResult:
        time.sleep(0.2)  # give the client time to subscribe
        return _fake_generate(media, **kwargs)

    monkeypatch.setattr(store_module.api, "generate", slow_generate)
    job_id = client.post(
        "/api/jobs",
        files={"file": ("talk.wav", b"audio", "audio/wav")},
        data={"formats": "vtt"},
    ).json()["job_id"]

    events: list[dict[str, Any]] = []
    with client.websocket_connect(f"/ws/jobs/{job_id}") as socket:
        while True:
            event = socket.receive_json()
            events.append(event)
            if event["type"] in {"done", "error"}:
                break

    kinds = {event["type"] for event in events}
    assert {"snapshot", "progress", "segment", "done"} <= kinds
    assert any(event.get("message") == "Halfway" for event in events)
    assert any(event.get("segment", {}).get("text") == "hello world" for event in events)


def test_auth_is_reused_from_nexsub_ui_auth(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("NEXSUB_UI_AUTH", "alice:secret")
    security._rate.clear()
    settings = WebConfig(jobs_dir=tmp_path / "jobs")
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/info").status_code == 401
        assert client.get("/api/info", auth=("alice", "wrong")).status_code == 401
        assert client.get("/api/info", auth=("alice", "secret")).status_code == 200

        token = client.post("/api/auth/token", auth=("alice", "secret")).json()["token"]
        assert security.validate_token(token)
        assert not security.validate_token("not-a-token")

        with pytest.raises(WebSocketDisconnect) as excinfo:
            with client.websocket_connect("/ws/jobs/missing?token=bad"):
                pass
        assert excinfo.value.code == 1008


def test_upload_validation(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(store_module.api, "generate", _fake_generate)
    bad_type = client.post("/api/jobs", files={"file": ("virus.exe", b"x")})
    assert bad_type.status_code == 415

    too_large = client.post("/api/jobs", files={"file": ("big.mp4", b"x" * (1024 * 1024 + 2))})
    assert too_large.status_code == 413

    ok = client.post(
        "/api/jobs",
        files={"file": ("../../evil name.mp4", b"x")},
        data={"formats": "srt"},
    )
    assert ok.status_code == 202
    job = client.app.state.store.get(ok.json()["job_id"])  # type: ignore[union-attr]
    assert job is not None
    assert job.options["filename"] == "evil_name.mp4"


def test_info_and_spa_fallback(client: TestClient) -> None:
    info = client.get("/api/info").json()
    assert info["version"] == __version__
    assert "small" in info["models"]
    assert info["device"] in {"cpu", "cuda"}
    assert info["max_upload_mb"] == 1
    assert client.get("/api/jobs/unknown").status_code == 404
    assert client.get("/").status_code == 200
    assert client.get("/some/ spa /route").status_code == 200


def test_burn_zip_file_sizes_and_output_subdir(client: TestClient, monkeypatch) -> None:
    seen: dict[str, object] = {}

    def generate_with_burn(media: str | Path, **kwargs: Any) -> GenerationResult:
        seen.update(kwargs)
        folder = Path(kwargs["output_dir"])
        folder.mkdir(parents=True, exist_ok=True)
        files: dict[str, Path] = {}
        for fmt in kwargs["formats"]:
            path = folder / f"talk.{fmt}"
            path.write_text(f"[{fmt}]", encoding="utf-8")
            files[fmt] = path
        burned = folder / "talk.burned.mp4"
        burned.write_bytes(b"video")
        return GenerationResult(
            transcript=Transcript([Segment(0, 1, "hi")], language="en", duration=1.0),
            files=files,
            burned_video=burned,
        )

    monkeypatch.setattr(store_module.api, "generate", generate_with_burn)
    response = client.post(
        "/api/jobs",
        files={"file": ("talk.mp4", b"video", "video/mp4")},
        data={
            "formats": "srt,vtt",
            "burn": "true",
            "font_size": "26",
            "output_dir": "subs/nested",
        },
    )
    assert response.status_code == 202
    data = _wait_done(client, response.json()["job_id"])
    assert set(data["files"]) == {"srt", "vtt", "burned"}
    assert data["file_sizes"]["srt"] > 0
    assert seen["burn"] is True
    assert seen["burn_options"] == {"font_size": 26}
    assert Path(str(seen["output_dir"])).name == "nested"

    burned = client.get(f"/api/jobs/{data['id']}/download", params={"format": "burned"})
    assert burned.status_code == 200
    assert burned.content == b"video"

    zipped = client.get(f"/api/jobs/{data['id']}/zip")
    assert zipped.status_code == 200
    assert "talk_subtitles.zip" in zipped.headers["content-disposition"]
    import zipfile
    with zipfile.ZipFile(__import__("io").BytesIO(zipped.content)) as archive:
        assert sorted(archive.namelist()) == ["talk.srt", "talk.vtt"]


def test_unsafe_output_dir_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/jobs",
        files={"file": ("talk.mp4", b"x")},
        data={"output_dir": "../../outside"},
    )
    assert response.status_code == 400
