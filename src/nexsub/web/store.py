"""In-memory job store with a serial background worker queue."""

from __future__ import annotations

import asyncio
import logging
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from .. import api
from .config import WebConfig
from .config import config as default_config
from .models import Job, JobStatus, segment_event

logger = logging.getLogger(__name__)

MAX_SEGMENTS = 5000
_CLEANUP_INTERVAL_SECONDS = 60


class JobStore:
    """Owns job records, their temp folders and the transcription workers.

    Transcription is CPU/disk bound, so it runs in a thread via
    ``asyncio.to_thread`` while progress events are pushed back onto the event
    loop. By default a single worker processes jobs one at a time.
    """

    def __init__(self, settings: WebConfig | None = None) -> None:
        self.config = settings or default_config
        self.jobs: dict[str, Job] = {}
        self.queue: asyncio.Queue[str] = asyncio.Queue()
        self.subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = {}
        self.loop: asyncio.AbstractEventLoop | None = None
        self._workers: list[asyncio.Task[None]] = []
        self._cleanup: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self.loop = asyncio.get_running_loop()
        self.config.root.mkdir(parents=True, exist_ok=True)
        self._prune()
        for index in range(self.config.workers):
            self._workers.append(
                asyncio.create_task(self._worker(), name=f"nexsub-web-worker-{index + 1}")
            )
        self._cleanup = asyncio.create_task(self._cleanup_loop(), name="nexsub-web-cleanup")

    async def stop(self) -> None:
        for task in self._workers:
            task.cancel()
        if self._cleanup is not None:
            self._cleanup.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        if self._cleanup is not None:
            await asyncio.gather(self._cleanup, return_exceptions=True)
        self._workers.clear()

    async def create_job(
        self,
        *,
        content: bytes,
        extension: str,
        display_name: str,
        options: dict[str, Any],
    ) -> Job:
        job_id = uuid.uuid4().hex
        folder = self.config.root / job_id
        job = Job(
            id=job_id,
            input_path=folder / f"input{extension}",
            output_dir=folder,
            options={**options, "filename": display_name},
        )
        # Register before awaiting I/O so the TTL sweeper cannot delete the
        # folder while it is still being written.
        self.jobs[job_id] = job
        await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=False)
        await asyncio.to_thread(job.input_path.write_bytes, content)
        self.queue.put_nowait(job_id)
        return job

    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    def subscribe(self, job_id: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=500)
        self.subscribers.setdefault(job_id, set()).add(queue)
        return queue

    def unsubscribe(self, job_id: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        listeners = self.subscribers.get(job_id)
        if listeners is not None:
            listeners.discard(queue)
            if not listeners:
                self.subscribers.pop(job_id, None)

    def publish(self, job_id: str, event: dict[str, Any]) -> None:
        for queue in list(self.subscribers.get(job_id, ())):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                logger.debug("Dropping event for slow WebSocket client (job %s)", job_id)

    def _emit(self, job_id: str, event: dict[str, Any]) -> None:
        """Thread-safe publish from the worker thread."""
        if self.loop is not None and self.loop.is_running():
            self.loop.call_soon_threadsafe(self.publish, job_id, event)

    async def _worker(self) -> None:
        while True:
            job_id = await self.queue.get()
            try:
                job = self.jobs.get(job_id)
                if job is None or job.status is not JobStatus.QUEUED:
                    continue
                job.status = JobStatus.PROCESSING
                job.started_at = time.time()
                job.updated_at = job.started_at
                job.message = "Transcribing"
                self.publish(job_id, {"type": "status", "status": "processing"})
                try:
                    await asyncio.to_thread(self._run, job)
                except Exception as exc:  # keep the queue alive after a bad job
                    logger.exception("Job %s failed", job_id)
                    job.status = JobStatus.ERROR
                    job.error = str(exc)
                    job.message = "Failed"
                    job.finished_at = time.time()
                    job.updated_at = job.finished_at
                    self.publish(job_id, {"type": "error", "error": job.error})
            finally:
                self.queue.task_done()

    def _run(self, job: Job) -> None:
        options = job.options

        def on_progress(fraction: float, message: str) -> None:
            job.progress = min(max(float(fraction), 0.0), 1.0)
            job.message = message
            job.updated_at = time.time()
            self._emit(job.id, {"type": "progress", "progress": job.progress, "message": message})

        def on_segment(segment: Any) -> None:
            event = segment_event(segment)
            if event["id"] is None:
                event["id"] = len(job.segments) + 1
            job.segments.append(event)
            if len(job.segments) > MAX_SEGMENTS:
                job.segments.pop(0)
            self._emit(job.id, {"type": "segment", "segment": event})

        subdir = Path(str(options.get("output_subdir") or ""))
        target_dir = job.output_dir / subdir if str(subdir) not in {"", "."} else job.output_dir
        font_size = options.get("font_size")
        result = api.generate(
            job.input_path,
            output_dir=target_dir,
            formats=options.get("formats") or ["srt", "vtt", "json", "txt"],
            translate_to=options.get("translate_to") or None,
            burn=bool(options.get("burn", False)),
            burn_options={"font_size": int(font_size)} if font_size is not None else None,
            model=options.get("model") or self.config.default_model,
            language=options.get("language") or None,
            task=options.get("task") or "transcribe",
            device=options.get("device") or self.config.default_device,
            vad_filter=bool(options.get("vad_filter", True)),
            initial_prompt=options.get("initial_prompt") or None,
            on_progress=on_progress,
            on_segment=on_segment,
        )

        # The final transcript is normalised (and possibly translated), so it
        # replaces the raw streamed cues once the run finishes.
        job.segments = [
            {**segment_event(segment), "id": index}
            for index, segment in enumerate(result.transcript, start=1)
        ][:MAX_SEGMENTS]
        job.files = {
            fmt: str(path.relative_to(job.output_dir)) for fmt, path in result.files.items()
        }
        if result.burned_video is not None:
            job.files["burned"] = str(result.burned_video.relative_to(job.output_dir))
        job.file_sizes = {}
        for key, name in job.files.items():
            try:
                job.file_sizes[key] = (job.output_dir / name).stat().st_size
            except OSError:
                pass
        job.language = result.transcript.language
        job.duration = result.transcript.duration
        job.status = JobStatus.DONE
        job.progress = 1.0
        job.message = "Done"
        job.finished_at = time.time()
        job.updated_at = job.finished_at
        self._emit(
            job.id,
            {
                "type": "done",
                "files": dict(job.files),
                "file_sizes": dict(job.file_sizes),
                "segments": list(job.segments),
                "language": job.language,
                "duration": job.duration,
            },
        )

    def snapshot_event(self, job: Job) -> dict[str, Any]:
        return {
            "type": "snapshot",
            "status": job.status.value,
            "progress": job.progress,
            "message": job.message,
            "segments": list(job.segments),
            "files": dict(job.files),
            "file_sizes": dict(job.file_sizes),
            "error": job.error,
        }

    async def _cleanup_loop(self) -> None:
        while True:
            await asyncio.sleep(_CLEANUP_INTERVAL_SECONDS)
            self._prune()

    def _prune(self) -> None:
        cutoff = time.time() - self.config.job_ttl_seconds
        for job_id, job in list(self.jobs.items()):
            if (job.finished_at or job.created_at) < cutoff:
                self.jobs.pop(job_id, None)
                self.subscribers.pop(job_id, None)
                shutil.rmtree(job.output_dir, ignore_errors=True)
        # Also remove folders left behind by an older process.
        if self.config.root.is_dir():
            for folder in self.config.root.iterdir():
                if folder.is_dir() and folder.name not in self.jobs:
                    shutil.rmtree(folder, ignore_errors=True)

    def public_root(self) -> Path:
        return Path(self.config.root)
