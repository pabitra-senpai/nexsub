"""Configuration shared by the web CLI, app and worker queue."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from ..env import default_output_dir


@dataclass
class WebConfig:
    default_model: str = "small"
    default_device: str = "auto"
    workers: int = 1
    max_upload_mb: int = 500
    job_ttl_seconds: int = 3600
    jobs_dir: Path | None = None

    @classmethod
    def from_env(cls) -> WebConfig:
        def integer(name: str, fallback: int) -> int:
            try:
                return int(os.environ.get(name, "").strip() or fallback)
            except ValueError:
                return fallback

        jobs_dir = os.environ.get("NEXSUB_WEB_JOBS_DIR", "").strip()
        return cls(
            default_model=os.environ.get("NEXSUB_WEB_MODEL", "").strip() or "small",
            default_device=os.environ.get("NEXSUB_WEB_DEVICE", "").strip() or "auto",
            workers=max(1, integer("NEXSUB_WEB_WORKERS", 1)),
            max_upload_mb=max(1, integer("NEXSUB_WEB_MAX_UPLOAD_MB", 500)),
            job_ttl_seconds=max(60, integer("NEXSUB_WEB_JOB_TTL", 3600)),
            jobs_dir=Path(jobs_dir).expanduser() if jobs_dir else None,
        )

    @property
    def root(self) -> Path:
        return self.jobs_dir or default_output_dir() / "web_jobs"


config = WebConfig.from_env()


def configure(
    *,
    default_model: str | None = None,
    default_device: str | None = None,
    workers: int | None = None,
    jobs_dir: str | Path | None = None,
) -> WebConfig:
    """Apply CLI overrides to the shared config (called before uvicorn starts)."""
    if default_model:
        config.default_model = default_model
    if default_device:
        config.default_device = default_device
    if workers is not None:
        config.workers = max(1, int(workers))
    if jobs_dir is not None:
        config.jobs_dir = Path(jobs_dir).expanduser()
    return config
