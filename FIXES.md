# nexsub — bug fixes applied

All fixes verified with `pytest` (73 passed, 2 skipped).

1. `src/nexsub/cli.py` — invalid `--max-chars` / `--max-duration` now produce a clean
   `error:` message instead of a raw traceback; `NEXSUB_OUTPUT_DIR` is now honoured
   when `-o` is omitted; other `OSError`s (permission/directory errors) are handled;
   `--font-size 0` is no longer silently dropped; `info` handles an invalid
   `NEXSUB_RUNTIME` cleanly.
2. `src/nexsub/engines/base.py` — `language="auto"` is normalised to `None` in the
   Python API (faster-whisper auto-detects only when no language is passed).
3. `src/nexsub/core/translate.py` — cue IDs are preserved after translation; empty
   translator results and empty-text cues no longer defeat the "every cue failed"
   safeguard.
4. `src/nexsub/core/device.py` — CPU fallback now forces `int8` when CUDA is
   requested but unavailable, matching the warning and the engine-level fallback.
5. `src/nexsub/core/models.py` — `Segment.shifted()` preserves cue duration when
   clamped at zero.
6. `src/nexsub/core/segmenter.py` — `--max-duration` now actually caps output cue
   durations; words are timed and grouped within both the character and duration
   limits.
7. `src/nexsub/core/formats.py` — timestamps use round-half-up instead of Python's
   banker's rounding.
8. `src/nexsub/core/burn.py` — apostrophes in subtitle paths are escaped correctly
   for ffmpeg's single-quoted filter values.
9. `src/nexsub/api.py` — the burned video is overwritten on repeat runs, consistent
   with the subtitle files.
10. `src/nexsub/ui.py` — `nexsub-ui` reports an invalid runtime setting cleanly.
11. `README.md` — corrected the documented scope of `NEXSUB_OUTPUT_DIR` and of the
    device information shown by `info` / the UI header.
12. `tests/test_regressions.py` — 13 new regression tests covering all of the above.
