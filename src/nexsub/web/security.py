"""Authentication, upload validation and small safety helpers for the web UI."""

from __future__ import annotations

import base64
import os
import re
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Depends, HTTPException, Request, WebSocket, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from ..core.auth import parse_auth

ALLOWED_EXTENSIONS = {
    ".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v",
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus",
}
_TOKEN_TTL_SECONDS = 600
_RATE_WINDOW_SECONDS = 60
_RATE_LIMIT = 30

_basic = HTTPBasic(auto_error=False)
_tokens: dict[str, float] = {}
_rate: dict[str, deque[float]] = defaultdict(deque)


def _expected_auth() -> tuple[str, str] | None:
    try:
        return parse_auth(os.environ.get("NEXSUB_UI_AUTH"))
    except ValueError as exc:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, str(exc)) from exc


def require_auth(
    credentials: HTTPBasicCredentials | None = Depends(_basic),  # noqa: B008
) -> None:
    """HTTP Basic auth, enabled only when ``NEXSUB_UI_AUTH`` is set."""
    expected = _expected_auth()
    if expected is None:
        return
    if credentials is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Basic"},
        )
    ok = secrets.compare_digest(credentials.username, expected[0]) and secrets.compare_digest(
        credentials.password, expected[1]
    )
    if not ok:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )


def issue_token() -> dict[str, float | str]:
    """Short-lived token for the WebSocket handshake (browsers cannot set headers)."""
    token = secrets.token_urlsafe(32)
    expiry = time.time() + _TOKEN_TTL_SECONDS
    _tokens[token] = expiry
    # Opportunistically drop expired tokens.
    for key in [key for key, value in _tokens.items() if value < time.time()]:
        _tokens.pop(key, None)
    return {"token": token, "expires_in": _TOKEN_TTL_SECONDS}


def validate_token(token: str | None) -> bool:
    if not token:
        return False
    expiry = _tokens.get(token)
    return expiry is not None and expiry > time.time()


def websocket_authorized(websocket: WebSocket) -> bool:
    """Accept a WS token or cached Basic credentials; no auth when unset."""
    expected = _expected_auth()
    if expected is None:
        return True
    if validate_token(websocket.query_params.get("token")):
        return True
    header = websocket.headers.get("authorization", "")
    if not header.lower().startswith("basic "):
        return False
    try:
        decoded = base64.b64decode(header.split(None, 1)[1], validate=True).decode("utf-8")
        username, password = decoded.split(":", 1)
    except (ValueError, UnicodeDecodeError):
        return False
    return secrets.compare_digest(username, expected[0]) and secrets.compare_digest(
        password, expected[1]
    )


def check_rate_limit(request: Request, *, limit: int = _RATE_LIMIT) -> None:
    """Per-IP sliding window for job creation (no external dependency)."""
    client = request.client.host if request.client else "unknown"
    now = time.time()
    hits = _rate[client]
    while hits and hits[0] < now - _RATE_WINDOW_SECONDS:
        hits.popleft()
    if len(hits) >= limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many jobs; try again shortly")
    hits.append(now)


def validate_upload(filename: str, size: int, max_bytes: int) -> tuple[str, str]:
    """Return ``(safe display name, extension)`` after validating an upload."""
    name = Path(filename or "").name
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Unsupported file type {suffix or '(none)'}; allowed: "
            + ", ".join(sorted(ALLOWED_EXTENSIONS)),
        )
    if size <= 0 or size > max_bytes:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File must be between 1 byte and {max_bytes / 1024 / 1024:.0f} MB",
        )
    display = re.sub(r"[^A-Za-z0-9._-]+", "_", name)[:120] or f"upload{suffix}"
    return display, suffix


def safe_subdir(value: str | None) -> Path:
    """Validate an optional relative output folder inside a job directory."""
    raw = (value or "").strip().replace("\\", "/")
    if not raw:
        return Path()
    path = Path(raw)
    if path.is_absolute() or any(part in {"..", "."} for part in path.parts):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Output folder must be a relative path without '..' segments",
        )
    return path


def ensure_within(path: Path, directory: Path) -> Path:
    """Resolve ``path`` and guarantee it stays inside ``directory``."""
    resolved = path.resolve()
    root = directory.resolve()
    if not resolved.is_relative_to(root) or resolved == root:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    if not resolved.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    return resolved
