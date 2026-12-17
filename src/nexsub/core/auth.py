"""Shared HTTP Basic credential parsing (``USER:PASSWORD``)."""

from __future__ import annotations


def parse_auth(value: str | None) -> tuple[str, str] | None:
    """Parse ``USER:PASSWORD`` for an interface that needs basic auth.

    ``None`` when unset; a malformed value raises :class:`ValueError` with a
    message suitable for a CLI or an API error response.
    """
    if not value:
        return None
    if ":" not in value:
        raise ValueError("--auth must use the form USER:PASSWORD")
    username, password = value.split(":", 1)
    if not username or not password:
        raise ValueError("--auth requires a non-empty username and password")
    return username, password
