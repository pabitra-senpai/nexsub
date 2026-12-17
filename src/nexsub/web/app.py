"""FastAPI application for the premium ``nexsub-web`` interface."""

from __future__ import annotations

from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from .. import __version__, env
from ..core.burn import ffmpeg_available
from ..core.device import resolve_device
from ..core.formats import SUPPORTED_FORMATS, normalise_format
from .config import WebConfig
from .config import config as default_config
from .security import (
    check_rate_limit,
    ensure_within,
    issue_token,
    require_auth,
    safe_subdir,
    validate_upload,
    websocket_authorized,
)
from .store import JobStore

STATIC_DIR = Path(__file__).parent / "static"
MODELS = ("tiny", "base", "small", "medium", "large-v3", "large-v2", "distil-large-v3")
TASKS = ("transcribe", "translate")


def create_app(settings: WebConfig | None = None) -> FastAPI:
    """Build an app with its own job store (tests pass a temporary config)."""
    config = settings or default_config
    store = JobStore(config)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await store.start()
        yield
        await store.stop()

    app = FastAPI(title="nexsub web", version=__version__, lifespan=lifespan)
    app.state.store = store
    app.state.config = config
    router = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])

    @router.post("/jobs", status_code=status.HTTP_202_ACCEPTED)
    async def create_job(
        request: Request,
        file: UploadFile = File(...),  # noqa: B008
        model: str = Form(""),  # noqa: B008
        language: str = Form("auto"),  # noqa: B008
        task: str = Form("transcribe"),  # noqa: B008
        translate_to: str = Form(""),  # noqa: B008
        vad_filter: bool = Form(True),  # noqa: B008
        initial_prompt: str = Form(""),  # noqa: B008
        device: str = Form("auto"),  # noqa: B008
        formats: str = Form(",".join(SUPPORTED_FORMATS)),  # noqa: B008
        burn: bool = Form(False),  # noqa: B008
        font_size: int | None = Form(None),  # noqa: B008
        output_dir: str = Form(""),  # noqa: B008
    ) -> dict[str, str]:
        check_rate_limit(request)
        limit = config.max_upload_mb * 1024 * 1024
        content = await file.read(limit + 1)
        display_name, extension = validate_upload(file.filename or "", len(content), limit)

        if task not in TASKS:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"task must be one of {TASKS}")
        subdir = safe_subdir(output_dir)
        requested: list[str] = []
        for item in formats.split(","):
            item = item.strip()
            if not item:
                continue
            try:
                fmt = normalise_format(item)
            except ValueError as exc:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
            if fmt not in requested:
                requested.append(fmt)
        if not requested:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "At least one format is required")

        options: dict[str, Any] = {
            "model": model.strip() or config.default_model,
            "language": (language or "").strip().lower() or None,
            "task": task,
            "translate_to": (translate_to or "").strip() or None,
            "vad_filter": vad_filter,
            "initial_prompt": (initial_prompt or "").strip() or None,
            "device": (device or "").strip() or config.default_device,
            "formats": requested,
            "burn": burn,
            "font_size": font_size,
            "output_subdir": str(subdir),
        }
        if options["language"] == "auto":
            options["language"] = None

        job = await store.create_job(
            content=content,
            extension=extension,
            display_name=display_name,
            options=options,
        )
        return {"job_id": job.id, "status": job.status.value}

    @router.get("/jobs/{job_id}")
    async def job_status(job_id: str) -> dict[str, Any]:
        job = store.get(job_id)
        if job is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown job")
        return job.public()

    @router.get("/jobs/{job_id}/media")
    async def media(job_id: str) -> FileResponse:
        job = store.get(job_id)
        if job is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown job")
        path = ensure_within(job.input_path, job.output_dir)
        media_types = {
            ".mp4": "video/mp4", ".mkv": "video/x-matroska", ".mov": "video/quicktime",
            ".webm": "video/webm", ".avi": "video/x-msvideo", ".m4v": "video/x-m4v",
            ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
            ".aac": "audio/aac", ".flac": "audio/flac", ".ogg": "audio/ogg",
            ".opus": "audio/ogg",
        }
        return FileResponse(path, media_type=media_types.get(path.suffix.lower(), "application/octet-stream"))

    @router.get("/jobs/{job_id}/download")
    async def download(job_id: str, format: str = "srt") -> FileResponse:
        job = store.get(job_id)
        if job is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown job")
        if format == "burned":
            name = job.files.get("burned")
            if not name:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "This job has no burned video")
            path = ensure_within(job.output_dir / name, job.output_dir)
            media_types = {
                ".mp4": "video/mp4", ".mkv": "video/x-matroska", ".mov": "video/quicktime",
                ".webm": "video/webm", ".avi": "video/x-msvideo",
            }
            return FileResponse(
                path,
                filename=Path(name).name,
                media_type=media_types.get(path.suffix.lower(), "video/mp4"),
            )
        try:
            fmt = normalise_format(format)
        except ValueError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
        name = job.files.get(fmt)
        if not name:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"No {fmt} file for this job")
        path = ensure_within(job.output_dir / name, job.output_dir)
        media_types = {
            "srt": "application/x-subrip",
            "vtt": "text/vtt",
            "txt": "text/plain; charset=utf-8",
            "json": "application/json",
        }
        return FileResponse(path, filename=Path(name).name, media_type=media_types[fmt])

    @router.get("/jobs/{job_id}/zip")
    async def download_zip(job_id: str) -> Response:
        """All subtitle/text files from a job in one ZIP (never the video)."""
        job = store.get(job_id)
        if job is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown job")
        buffer = BytesIO()
        with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
            for name in job.files.values():
                if name == job.files.get("burned"):
                    continue
                path = ensure_within(job.output_dir / name, job.output_dir)
                archive.write(path, Path(name).name)
        stem = Path(str(job.options.get("filename") or "subtitles")).stem
        return Response(
            buffer.getvalue(),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{stem}_subtitles.zip"'},
        )

    @router.get("/info")
    async def info() -> dict[str, Any]:
        selection = resolve_device("auto", "auto")
        runtime = env.detect_runtime()
        return {
            "version": __version__,
            "models": list(MODELS),
            "formats": list(SUPPORTED_FORMATS),
            "device": selection.device,
            "compute_type": selection.compute_type,
            "cuda_devices": selection.cuda_devices,
            "runtime": runtime.value,
            "ffmpeg": ffmpeg_available(),
            "default_model": config.default_model,
            "default_device": config.default_device,
            "max_upload_mb": config.max_upload_mb,
            "workers": config.workers,
        }

    @router.post("/auth/token")
    async def auth_token() -> dict[str, float | str]:
        return issue_token()

    app.include_router(router)

    @app.websocket("/ws/jobs/{job_id}")
    async def job_socket(websocket: WebSocket, job_id: str) -> None:
        if not websocket_authorized(websocket):
            await websocket.close(code=1008)
            return
        job = store.get(job_id)
        if job is None:
            await websocket.close(code=1008)
            return
        queue = store.subscribe(job_id)
        await websocket.accept()
        try:
            await websocket.send_json(store.snapshot_event(job))
            if job.status.value in {"done", "error"}:
                await websocket.send_json(
                    {"type": job.status.value, "error": job.error, "files": dict(job.files)}
                )
                return
            while True:
                event = await queue.get()
                await websocket.send_json(event)
                if event.get("type") in {"done", "error"}:
                    return
        except WebSocketDisconnect:
            pass
        finally:
            store.unsubscribe(job_id, queue)

    assets = STATIC_DIR / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        if full_path.startswith(("api/", "ws/")):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
        index = STATIC_DIR / "index.html"
        if index.is_file():
            return FileResponse(index)
        return HTMLResponse(
            "<!doctype html><meta charset='utf-8'><title>nexsub web</title>"
            "<body style='font-family:system-ui;padding:3rem'>"
            "<h1>nexsub web</h1><p>The frontend bundle is not built yet. "
            "Run <code>npm run build</code> in <code>web/</code>.</p></body>"
        )

    return app


app = create_app()
