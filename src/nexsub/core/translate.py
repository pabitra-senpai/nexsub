"""Optional per-cue translation that preserves subtitle timing.

The ``translate`` extra installs ``deep-translator``. Translation is done one
cue at a time so start/end times never shift, at the cost of more requests for
very long files.
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

from .models import Segment, Transcript

logger = logging.getLogger(__name__)


class Translator(Protocol):
    def translate(self, text: str) -> str: ...


def _google_translator(source: str, target: str) -> Translator:
    try:
        from deep_translator import GoogleTranslator
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError(
            "Translation needs the optional 'translate' extra. Install it with "
            '`pip install "nexsub[translate]"`.'
        ) from exc
    return GoogleTranslator(source=source, target=target)


def translate_text(text: str, target: str, *, source: str = "auto") -> str:
    """Translate a single string using the free Google web endpoint."""
    if not text.strip():
        return text
    return _google_translator(source or "auto", target).translate(text) or text


def translate_transcript(
    transcript: Transcript,
    target: str,
    *,
    source: str | None = None,
    translator: Translator | None = None,
    on_progress: Any | None = None,
    retries: int = 1,
) -> Transcript:
    """Translate every cue in ``transcript`` without changing cue timing.

    ``translator`` can be any object with a ``translate(text)`` method, which
    keeps the function testable without network access. Cues that fail after
    ``retries`` attempts are kept in their original language and logged.
    """
    target = (target or "").strip()
    if not target:
        raise ValueError("A target language code is required (for example 'bn' or 'en').")
    if translator is None:
        translator = _google_translator(source or "auto", target)

    segments: list[Segment] = []
    failures = 0
    attempts = 0
    total = len(transcript.segments)
    for index, segment in enumerate(transcript.segments):
        translated = segment.text
        if segment.text:
            attempts += 1
            last_error: object = "translator returned empty text"
            for attempt in range(retries + 1):
                try:
                    candidate = translator.translate(segment.text)
                    if candidate and candidate.strip():
                        translated = candidate.strip()
                        break
                    last_error = "translator returned empty text"
                except Exception as exc:  # network errors from the provider
                    last_error = exc
                if attempt >= retries:
                    failures += 1
                    logger.warning(
                        "Translation failed for cue %s (%s); keeping original text.",
                        index + 1,
                        last_error,
                    )
        segments.append(Segment(segment.start, segment.end, translated, id=segment.id))

        if on_progress is not None and total:
            on_progress((index + 1) / total, f"Translated {index + 1}/{total} cues")

    if attempts and failures == attempts:
        raise RuntimeError(
            "Translation failed for every cue. Check your network connection or "
            "try again with a different target language."
        )

    metadata = dict(transcript.metadata)
    metadata["translated_from"] = transcript.language or source or "auto"
    metadata["translated_to"] = target

    return Transcript(
        segments=segments,
        language=target,
        language_probability=None,
        duration=transcript.duration,
        source=transcript.source,
        metadata=metadata,
    )
