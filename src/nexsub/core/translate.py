"""Optional translation that preserves subtitle timing.

The ``translate`` extra installs ``deep-translator``. Cues are translated in
batches when the translator supports ``translate_batch`` (deep-translator
does), which keeps the request count low for long files. Start and end times
are never touched: translated text replaces the cue text in place.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any, Protocol

from .models import Segment, Transcript

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 20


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


def _chunks(items: list[tuple[int, str]], size: int) -> Iterator[list[tuple[int, str]]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _try_batch(batch: Any, texts: list[str], retries: int) -> list[str] | None:
    """Call ``batch(texts)`` up to ``retries + 1`` times; ``None`` on failure."""
    for _ in range(retries + 1):
        try:
            candidate = batch(texts)
        except Exception as exc:  # network errors from the provider
            logger.debug("Batch translation failed: %s", exc)
            continue
        if isinstance(candidate, (list, tuple)) and len(candidate) == len(texts):
            return [item.strip() if isinstance(item, str) else "" for item in candidate]
        logger.debug(
            "Batch translation returned %r for %s texts; retrying cue by cue.",
            candidate,
            len(texts),
        )
    return None


def translate_transcript(
    transcript: Transcript,
    target: str,
    *,
    source: str | None = None,
    translator: Translator | None = None,
    on_progress: Any | None = None,
    retries: int = 1,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> Transcript:
    """Translate every cue in ``transcript`` without changing cue timing.

    ``translator`` can be any object with a ``translate(text)`` method, which
    keeps the function testable without network access. When it also exposes
    ``translate_batch(texts)``, cues are sent ``batch_size`` at a time and any
    cue whose batched result is missing or blank is retried on its own. Cues
    that still fail after ``retries`` attempts keep their original text and
    are logged.
    """
    target = (target or "").strip()
    if not target:
        raise ValueError("A target language code is required (for example 'bn' or 'en').")
    if translator is None:
        translator = _google_translator(source or "auto", target)

    texts = [segment.text for segment in transcript.segments]
    translated = list(texts)
    pending = [(index, text) for index, text in enumerate(texts) if text]
    total = len(pending)
    resolved: set[int] = set()
    failures = 0

    def report(finished: int) -> None:
        if on_progress is not None and total:
            on_progress(finished / total, f"Translated {finished}/{total} cues")

    # Batched requests first; anything the batch cannot deliver falls back to
    # per-cue translation below, which also covers translators without batching.
    batch = getattr(translator, "translate_batch", None)
    if callable(batch) and total > 1 and batch_size > 1:
        for chunk in _chunks(pending, max(1, int(batch_size))):
            results = _try_batch(batch, [text for _, text in chunk], retries)
            if results is None:
                continue
            for (index, _), item in zip(chunk, results, strict=True):
                if item:
                    translated[index] = item
                    resolved.add(index)
            report(len(resolved))

    for index, text in pending:
        if index in resolved:
            continue
        last_error: object = "translator returned empty text"
        for _ in range(retries + 1):
            try:
                candidate = translator.translate(text)
            except Exception as exc:  # network errors from the provider
                last_error = exc
                continue
            if candidate and candidate.strip():
                translated[index] = candidate.strip()
                resolved.add(index)
                break
            last_error = "translator returned empty text"
        if index not in resolved:
            failures += 1
            logger.warning(
                "Translation failed for cue %s (%s); keeping original text.",
                index + 1,
                last_error,
            )
        report(len(resolved) + failures)

    if total and failures == total:
        raise RuntimeError(
            "Translation failed for every cue. Check your network connection or "
            "try again with a different target language."
        )

    segments = [
        Segment(segment.start, segment.end, translated[index], id=segment.id)
        for index, segment in enumerate(transcript.segments)
    ]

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
