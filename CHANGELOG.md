# Changelog

## 0.2.1 — 2026-12-17

- **Feature parity with the removed Gradio UI.** The web studio now supports
  burn-in (with font size), a relative output folder, per-file sizes and a
  one-click ZIP download of all subtitle files; the burned video downloads
  separately via `?format=burned`.
- Guide and Examples panels added to the landing page (EN/BN).
- Output-folder paths are validated against traversal; downloads are resolved
  with `is_relative_to` so nested job outputs remain contained.

## 0.2.0 — 2026-12-17

- **Gradio removed.** The `ui` extra, `nexsub-ui` entry point, `src/nexsub/ui.py`
  and Gradio-only tests are gone. There is now one web interface: `nexsub-web`.
- **Colab launches the web studio.** `notebooks/nexsub_colab.ipynb` installs
  `nexsub[web,translate]` and prints a public `https://*.trycloudflare.com` URL;
  no Gradio link is produced. `notebooks/nexsub_web_colab.ipynb` was merged into it.
- Auth parsing (`USER:PASSWORD`) moved to `core/auth.py` so the web app has no
  dependency on the removed UI module.
- Docker images install only `web`, expose 8000 and default to `nexsub-web`;
  CI dropped the Gradio 5/6 matrix.
- README rewritten around the CLI + web studio.

## 0.1.7 — 2026-12-17

- **Colab fix for `nexsub-web --share`:** the server now runs in a background
  thread with its own event loop, so the notebook cell returns immediately and
  prints the Cloudflare URL instead of blocking or failing inside Colab's
  already-running loop. The tunnel handle is kept alive for the kernel's
  lifetime. The web notebook states clearly that it is not the Gradio notebook.
- Tests for Colab CLI launch and share-tunnel URL parsing.

## 0.1.6 — 2026-12-17

- **New premium web UI (`nexsub-web`).** FastAPI + uvicorn backend with a job
  queue, REST + WebSocket progress/cue streaming, auth via `NEXSUB_UI_AUTH`,
  upload/type/size validation, TTL cleanup and rate limiting.
- **React studio.** Vite + TypeScript + Tailwind + Framer Motion + lucide-react
  frontend with dark/light themes, EN/BN i18n, reduced-motion support, upload
  and advanced settings, live processing view, a synced subtitle editor with
  inline text/timing edits, timeline, edited exports and IndexedDB history.
- **Prebuilt bundle committed** to `src/nexsub/web/static/` so `pip install
  nexsub[web] @ git+https://…` works without npm; CI rebuilds and compares it.
- **`--share`** opens a Cloudflare quick tunnel (auto-downloads cloudflared),
  with a loud warning when no password is set, and works in Colab via the new
  `notebooks/nexsub_web_colab.ipynb`.
- **Docker** images are multi-stage (Node build → Python runtime), expose 7860
  and 8000, and keep Gradio as the default entry point.
- **Core hook:** optional `on_segment` callback in `TranscribeOptions`,
  `api.transcribe()` and `api.generate()` for live cue streaming without
  duplicating ASR logic.

## 0.1.5 — 2026-12-17

- **Batched translation.** `translate_transcript()` now uses
  `translator.translate_batch()` when available (deep-translator provides it),
  sending up to 20 cues per request instead of one. Cues whose batched result
  is missing or blank are retried individually, so the "keep the original text"
  and "raise if every cue fails" behaviour is unchanged. Pass
  `batch_size=1` to force the old per-cue path.
- **Translated files are named after the target language.** A run with
  `--translate bn` writes `talk.bn.srt` (and `.bn.vtt`, `.bn.json`, …) instead
  of overwriting `talk.srt`; the burned video follows the same stem
  (`talk.bn.burned.mp4`).
- **Half precision on CPU is handled.** `--device cpu --compute-type float16`
  (or `int8_float16`) now logs a clear warning and runs with `int8` instead of
  failing inside CTranslate2; the warning also appears in transcript metadata
  and the web UI.

## 0.1.4 — 2026-12-17

- **Segmentation keeps full audio coverage.** `max_duration` now only limits
  merging and word grouping; cues are never truncated to fit it. A short cue
  over a long pause (for example a single word spanning 12 s) previously ended
  at 7 s, leaving the rest of that audio without subtitles.
- **Pipeline progress is monotonic.** `nexsub.generate(..., on_progress=...)`
  maps transcription to 0–0.8 when translation follows and translation to
  0.8–1.0, so the UI progress bar no longer jumps back to near zero when
  translation starts.
- **UI staging folders are cleaned up.** `nexsub-ui` copies outputs into a
  temporary folder for download links; folders older than 6 hours are now
  removed on the next run instead of accumulating (including burned videos).
- **Injecting an engine is explicit.** Passing an `Engine` instance together
  with `model` / `device` / `compute_type` / `engine_options` now logs a
  warning that those options are ignored (documented in the README).
- **Packaging and docs.** The README logo uses an absolute URL (works on
  PyPI), `assets/` is included in the sdist, and `FIXES.md` became this
  changelog.

## 0.1.3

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
   limits. (Superseded in 0.1.4: the cap truncated cues; see above.)
7. `src/nexsub/core/formats.py` — timestamps use round-half-up instead of Python's
   banker's rounding.
8. `src/nexsub/core/burn.py` — apostrophes in subtitle paths are escaped correctly
   for ffmpeg's single-quoted filter values.
9. `src/nexsub/api.py` — the burned video is overwritten on repeat runs, consistent
   with the subtitle files.
10. `src/nexsub/ui.py` — `nexsub-ui` reports an invalid runtime setting cleanly.
11. `README.md` — corrected the documented scope of `NEXSUB_OUTPUT_DIR` and of the
    device information shown by `info` / the UI header.
12. `tests/test_regressions.py` — 13 new regression tests covering the above.
