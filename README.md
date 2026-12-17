<p align="center">
  <img src="https://raw.githubusercontent.com/pabitra-senpai/nexsub/main/assets/nexsub-logo.svg" alt="nexsub — subtitles from audio and video" width="720">
</p>

<p align="center">
  <strong>Subtitles from audio and video, powered by faster-whisper.</strong><br>
  One package for Colab, laptops, servers, and containers.
</p>

<p align="center">
  <a href="https://github.com/pabitra-senpai/nexsub/actions/workflows/ci.yml">
    <img alt="CI" src="https://github.com/pabitra-senpai/nexsub/actions/workflows/ci.yml/badge.svg">
  </a>
  <a href="LICENSE">
    <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg">
  </a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-blue.svg">
  <a href="https://github.com/pabitra-senpai/nexsub/stargazers">
    <img alt="GitHub stars" src="https://img.shields.io/github/stars/pabitra-senpai/nexsub?style=flat">
  </a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#cli">CLI</a> ·
  <a href="#python-api">Python API</a> ·
  <a href="#web-ui">Web UI</a> ·
  <a href="#colab">Colab</a> ·
  <a href="#docker">Docker</a> ·
  <a href="#premium-web-ui">Web studio</a>
</p>

---

**nexsub** turns audio and video into **SRT, WebVTT, TXT, and JSON** subtitles. It
runs Whisper models through [faster-whisper](https://github.com/SYSTRAN/faster-whisper),
cleans up cue timing, optionally translates subtitles, and can burn them into a
video with ffmpeg.

It ships as three things built on one core:

- a **CLI** (`nexsub`) for scripts and batch jobs,
- a **Gradio web UI** (`nexsub-ui`) with optional password protection,
- a **Python API** (`import nexsub`) for your own pipelines.

Google Colab is **one supported runtime, not a dependency**. The same wheel runs
on a laptop, in a container, and on a headless server. All Colab-specific code
lives in [`src/nexsub/env.py`](src/nexsub/env.py) and the
[thin Colab notebook](notebooks/nexsub_colab.ipynb).

<p align="center">
  <a href="https://colab.research.google.com/github/pabitra-senpai/nexsub/blob/main/notebooks/nexsub_colab.ipynb">
    <img alt="Open In Colab" src="https://colab.research.google.com/assets/colab-badge.svg">
  </a>
</p>

## Quick start

```bash
# 1. Install the CLI, UI, and translation extras straight from GitHub
python -m pip install "nexsub[ui,translate] @ git+https://github.com/pabitra-senpai/nexsub.git"

# 2. Generate SRT and VTT subtitles next to the input file
nexsub transcribe talk.mp4 -f srt,vtt

# 3. Or launch the web UI at http://127.0.0.1:7860
nexsub-ui
```

There is no PyPI release yet, so install from this repository. CPU transcription
works out of the box; CUDA is used automatically when it is available.

<details>
<summary><strong>Contents</strong></summary>

- [Features](#features)
- [Installation](#installation)
- [CLI](#cli)
- [Web UI](#web-ui)
- [Python API](#python-api)
- [Runtime guides](#runtime-guides)
  - [Colab](#colab)
  - [Local machine](#local-machine)
  - [Docker](#docker)
  - [Headless server](#headless-server)
  - [Hugging Face Spaces](#hugging-face-spaces)
- [How it works](#how-it-works)
- [Models](#models)
- [Configuration](#configuration)
- [Output formats](#output-formats)
- [Project layout](#project-layout)
- [Development](#development)
- [Contributing](#contributing)
- [Troubleshooting](#troubleshooting)
- [Security and privacy](#security-and-privacy)
- [Limitations](#limitations)
- [Acknowledgements](#acknowledgements)
- [Author](#author)
- [License](#license)

</details>

## Features

| Feature | What it does |
| --- | --- |
| **Fast default engine** | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) via CTranslate2, with a small engine interface for adding others. |
| **Automatic device selection** | CUDA → GPU `float16`; otherwise CPU `int8` with a clear warning. Finds CUDA libraries from `nvidia-*-cu12` wheels and `/usr/local/cuda*`, and falls back to CPU instead of crashing when they are missing. Override with `--device` and `--compute-type`. |
| **Readable cues** | Long segments are split at word boundaries with proportional timing; short fragments are merged. Overlaps and empty cues are repaired, and cues are never truncated, so no stretch of audio loses its subtitles. |
| **Four formats** | SRT, WebVTT, TXT, and JSON, including detected language and duration metadata. |
| **Optional translation** | Batched cue translation with `nexsub[translate]` (20 cues per request); timing never shifts. |
| **Optional burn-in** | Render subtitles into an MP4/MKV with the system `ffmpeg`. |
| **Three interfaces** | `nexsub`, `nexsub-ui`, and `import nexsub`. |
| **Premium web studio** | `nexsub-web`: a FastAPI + React interface with live cue streaming, a synced subtitle editor, history and public share links. |
| **Portable** | CPU and GPU Docker images, a thin Colab notebook, and CI on Python 3.10–3.13. |
| **Clean repo** | No hardcoded paths, no committed media, no secrets. |

## Installation

### Requirements

- **Python 3.10+**
- An **NVIDIA GPU** is optional. Without one, nexsub uses CPU `int8`.
- **ffmpeg** is only needed for `--burn` (burn-in). Audio/video decoding is
  handled by faster-whisper's bundled libraries.
- The first run downloads the selected Whisper model from Hugging Face.
- PyAV is currently pinned to `<19` because faster-whisper 1.2.x passes an
  argument that PyAV 19 removed.

### From GitHub

```bash
# CLI + Python API only
python -m pip install "nexsub @ git+https://github.com/pabitra-senpai/nexsub.git"

# Add the web UI
python -m pip install "nexsub[ui] @ git+https://github.com/pabitra-senpai/nexsub.git"

# Add the web UI and translation
python -m pip install "nexsub[ui,translate] @ git+https://github.com/pabitra-senpai/nexsub.git"
```

### Extras

| Extra | Adds | Entry point / module |
| --- | --- | --- |
| `ui` | Gradio web interface | `nexsub-ui` |
| `web` | FastAPI backend + bundled React studio | `nexsub-web` |
| `translate` | Batched cue translation via deep-translator | `nexsub.core.translate` |
| `dev` | pytest, pytest-cov, ruff, build | development only |

### From a clone

```bash
git clone https://github.com/pabitra-senpai/nexsub.git
cd nexsub
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[ui,translate]"
```

### ffmpeg

Only burn-in needs the system binary:

```bash
# Debian / Ubuntu
sudo apt install ffmpeg

# macOS
brew install ffmpeg

# Windows (winget)
winget install Gyan.FFmpeg
```

## CLI

```bash
nexsub --help
nexsub transcribe --help
nexsub info
```

### Common commands

```bash
# SRT next to the input file
nexsub transcribe talk.mp4

# Several formats into a folder
nexsub transcribe talk.mp4 -f srt,vtt,json -o subs/

# Force language and use a larger model
nexsub transcribe interview.m4a --model medium --language en

# Skip voice activity detection and give the model a hint
nexsub transcribe panel.mp4 --no-vad --initial-prompt "Nexsub, CTranslate2, ffmpeg"

# Translate cues to Bengali into talk.bn.srt (needs nexsub[translate])
nexsub transcribe talk.mp4 --translate bn

# Burn subtitles into a copy of the video (needs ffmpeg)
nexsub transcribe talk.mp4 --burn --font-size 26

# Machine-readable runtime information
nexsub info --json
```

Written file paths go to **stdout**, one per line, so the CLI composes with
shell scripts. Progress and warnings go to **stderr**. Use `-q` to silence
progress and `-v` for debug logging.

### Options

| Option | Default | Description |
| --- | --- | --- |
| `--model` | `small` | Model name or local path: `tiny`, `base`, `small`, `medium`, `large-v3`, `distil-large-v3`, … |
| `--language` | auto | ISO-639-1 code (`en`, `bn`, `hi`, …), or `auto` |
| `--task` | `transcribe` | `transcribe`, or Whisper's `translate` (English output only) |
| `--device` | `auto` | `auto`, `cpu`, or `cuda` |
| `--compute-type` | `auto` | `int8`, `float16`, `float32`, … (auto: `float16` on CUDA, `int8` on CPU; `float16`/`int8_float16` fall back to `int8` on CPU with a warning) |
| `--beam-size` | `5` | Beam search width |
| `--no-vad` | off | Disable voice activity detection |
| `--initial-prompt` | – | Hint text for names and terminology |
| `--max-chars` | `84` | Maximum characters per cue |
| `--max-duration` | `7` | Maximum cue duration in seconds when merging |
| `--no-merge` | off | Keep short adjacent cues separate |
| `-f, --format` | `srt` | Comma-separated: `srt`, `vtt`, `txt`, `json` |
| `-o, --output-dir` | input's folder | Where subtitle files are written |
| `--translate LANG` | off | Translate cues after transcription; files get a `.LANG` suffix (`talk.bn.srt`) |
| `--burn` | off | Burn an SRT into the input video |
| `--font-size` | ffmpeg default | Burn-in font size |
| `-q` / `-v` | off | Quiet progress / debug logging |

### Example output

```srt
1
00:00:00,000 --> 00:00:02,480
Welcome to nexsub.

2
00:00:02,480 --> 00:00:06,120
Subtitles are generated locally on your machine.
```

## Web UI

```bash
nexsub-ui
```

Open <http://127.0.0.1:7860>, upload an audio or video file, choose the model,
language, formats, and optional translation, then download the results.

The page is laid out top to bottom:

- a **banner** with the detected runtime, CUDA devices, and ffmpeg availability,
- the **controls** on the left and the **results** on the right: an SRT preview,
  a status line with cue counts and file sizes, **individual download links**
  for every produced file, and a **ZIP button** that downloads all subtitle
  files from the run in one click (the burned video stays a separate download —
  re-zipping it would only duplicate a large, already-compressed file),
- a **Guide** panel explaining what every control does, and an **Examples**
  panel with recipes (Bengali subtitles, burn-in, transcripts, …) paired with
  the equivalent CLI command — so first-time users can see what each option is
  for without leaving the page.

Downloads are staged in a private temporary folder before they are served, so
links keep working when the output directory is relative, read-only, or behind
a `--share` tunnel.

```bash
# Expose on a server with basic auth
nexsub-ui --host 0.0.0.0 --port 7860 --auth alice:correct-horse-battery-staple

# Keep the password out of shell history
export NEXSUB_UI_AUTH='alice:correct-horse-battery-staple'
nexsub-ui --host 0.0.0.0

# Public Gradio tunnel, no port forwarding
nexsub-ui --share
```

The UI shows the detected runtime and whether CUDA is available. `--share` uses
Gradio's tunnel and is **not** a replacement for authentication. For a public
deployment, terminate TLS and add rate limiting at a reverse proxy.

## Premium web UI (`nexsub-web`)

A studio-grade alternative to the Gradio page, built with FastAPI + uvicorn and
a React/Vite/TypeScript frontend (Tailwind CSS, Framer Motion, lucide-react).
Dark/light themes, English/Bengali interface, live transcript streaming, a
player-synced subtitle editor and job history.

```bash
python -m pip install "nexsub[web,translate] @ git+https://github.com/pabitra-senpai/nexsub.git"
nexsub-web                                  # http://127.0.0.1:8000
nexsub-web --host 0.0.0.0 --port 8000 --no-browser
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `--host` | `127.0.0.1` | Bind address (`0.0.0.0` on a server or in Colab) |
| `--port` | `8000` | Listen port |
| `--share` | off | Public `https://*.trycloudflare.com` link via cloudflared |
| `--model` | `small` | Default model pre-selected in the UI |
| `--device` | `auto` | Default device (`auto`, `cpu`, `cuda`) |
| `--workers` | `1` | Parallel transcription workers |
| `--no-browser` | off | Do not open a browser tab |

Upload a file, watch cues appear as the engine produces them, then click any
line to seek in the player, edit text or timestamps inline, and export edited
SRT/VTT/JSON/TXT. Recent jobs are kept in the browser's IndexedDB.

> Visual previews (SVG, not captured screenshots):
> [studio](assets/screenshots/studio.svg) · [editor](assets/screenshots/editor.svg).
> Replace them with real captures from a running instance when convenient.

**Why the bundle is committed.** `pip install "nexsub[web] @ git+https://…"`
never runs npm, so `src/nexsub/web/static/` contains the prebuilt frontend.
Rebuild it with `cd web && npm ci && npm run build`. CI's `frontend` job runs
`npm test` and `npm run check-bundle`, which rebuilds into a temporary folder
and fails if the committed bundle is stale. The wheel build also asserts that
the bundle is packaged.

**Public links.** `nexsub-web --share` downloads `cloudflared` into
`~/.cache/nexsub/bin` (or uses the one on `PATH`), starts a Cloudflare quick
tunnel and prints the public URL. Without `NEXSUB_UI_AUTH` it prints a loud
warning: the link has **no password**. Never share sensitive media this way;
set credentials first:

```bash
export NEXSUB_UI_AUTH='alice:correct-horse-battery-staple'
nexsub-web --share --no-browser
```

HTTP Basic protects every `/api/*` route; WebSocket clients get a short-lived
token from `/api/auth/token` because browsers cannot set headers on a
WebSocket handshake. Uploads are limited by extension and by
`NEXSUB_WEB_MAX_UPLOAD_MB`, stored under a random job ID, and job folders older
than `NEXSUB_WEB_JOB_TTL` are deleted automatically. For a permanent public
deployment, put TLS and a reverse proxy in front.

| API | Purpose |
| --- | --- |
| `POST /api/jobs` | multipart upload + options → `job_id` |
| `GET /api/jobs/{id}` | status, progress, cues, files |
| `WS /ws/jobs/{id}` | live progress and streamed cues |
| `GET /api/jobs/{id}/download?format=srt\|vtt\|json\|txt` | subtitle download |
| `GET /api/jobs/{id}/media` | the uploaded media for the editor player |
| `GET /api/info` | version, models, device, limits |
| `POST /api/auth/token` | short-lived WebSocket token (Basic protected) |

Google Colab: use [notebooks/nexsub_web_colab.ipynb](https://colab.research.google.com/github/pabitra-senpai/nexsub/blob/main/notebooks/nexsub_web_colab.ipynb).

## Python API

```python
import nexsub

transcript = nexsub.transcribe("talk.mp4", model="small")

print(transcript.language, len(transcript), transcript.duration)
for cue in transcript:
    print(f"{cue.start:.2f}–{cue.end:.2f}: {cue.text}")

nexsub.write(transcript, "talk.srt")
nexsub.write(transcript, "talk.vtt", "vtt")
nexsub.write(transcript, "talk.json", "json")
```

### Full pipeline

```python
import nexsub

result = nexsub.generate(
    "talk.mp4",
    output_dir="subs",
    formats=["srt", "vtt"],
    translate_to=None,        # e.g. "bn" with nexsub[translate]
    burn=False,               # True with ffmpeg installed
    model="small",
    on_progress=lambda fraction, message: print(f"{fraction:0.0%} {message}"),
)

for fmt, path in result.files.items():
    print(fmt, path)

print(result.burned_video)    # Path or None
print(result.transcript)      # Transcript with normalised cues
```

### Reuse a loaded model

```python
from nexsub.core.transcribe import Transcriber
from nexsub.engines.base import create_engine

with Transcriber(create_engine("faster-whisper", model_size="small")) as transcriber:
    first = transcriber.transcribe("one.mp4")
    second = transcriber.transcribe("two.mp4")
```

`Transcriber` closes the engine on exit. When you pass a pre-built engine to
`nexsub.transcribe(..., engine=engine)`, the caller keeps ownership, and
`model` / `device` / `compute_type` / `engine_options` are ignored (configure the
engine itself; a warning is logged if you pass them together).

`on_progress` in `nexsub.generate()` covers the whole pipeline: transcription
runs 0–0.8 when translation is requested (0–1 otherwise) and translation covers
the rest, so progress never moves backwards between stages.

### Tune segmentation

```python
from nexsub import SegmentationConfig, transcribe

transcript = transcribe(
    "talk.mp4",
    segmentation=SegmentationConfig(
        max_chars=64,
        max_duration=5.0,
        max_gap=0.5,
        merge=True,
    ),
)
```

### Render text without writing a file

```python
import nexsub

transcript = nexsub.transcribe("talk.mp4")
srt = nexsub.to_srt(transcript)                    # wrap at 42 characters
plain = nexsub.to_vtt(transcript, line_length=None) # no wrapping
txt = nexsub.to_txt(transcript, timestamps=True)
data = nexsub.to_json(transcript)
```

## Runtime guides

### Colab

1. Open [notebooks/nexsub_colab.ipynb](https://colab.research.google.com/github/pabitra-senpai/nexsub/blob/main/notebooks/nexsub_colab.ipynb).
2. Optionally choose **Runtime → Change runtime type → T4 GPU**.
3. Run the install cell, then the launch cell. A public Gradio link is printed.

For the React studio use
[notebooks/nexsub_web_colab.ipynb](https://colab.research.google.com/github/pabitra-senpai/nexsub/blob/main/notebooks/nexsub_web_colab.ipynb)
instead — it installs `nexsub[web,translate]` and launches `nexsub-web --share`
from Python, returning the public URL immediately.

The notebook is intentionally thin: it `pip install`s this package and calls
`nexsub.ui.launch(share=True)`. Outputs go to `/content/nexsub_outputs`.

Colab usually has CUDA runtime libraries from its PyTorch install. nexsub looks
for them in `nvidia-*-cu12` wheels and `/usr/local/cuda*` and preloads them
before loading the model. If they cannot be loaded, transcription continues on
the CPU instead of failing — the banner and the result panel say so, and the run
is simply slower. Check what was detected with:

```python
!nexsub info
```

To keep files across sessions, mount Drive and point nexsub at it **before**
launching the UI:

```python
from google.colab import drive
drive.mount("/content/drive")

import os
os.environ["NEXSUB_OUTPUT_DIR"] = "/content/drive/MyDrive/nexsub"
```

You can also use the CLI inside a Colab cell:

```bash
!nexsub transcribe sample.mp4 -f srt,vtt -o /content/nexsub_outputs
```

### Local machine

```bash
# CPU — selected automatically
nexsub transcribe talk.mp4

# NVIDIA GPU: install CUDA 12 runtime libraries, then let auto-detection work
python -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"
nexsub transcribe talk.mp4 --device cuda

# CUDA installed somewhere unusual (e.g. a custom toolkit)
export NEXSUB_CUDA_LIB_DIRS=/opt/cuda/lib64:/usr/lib/nvidia
nexsub transcribe talk.mp4

# Force CPU even on a GPU machine
nexsub transcribe talk.mp4 --device cpu --compute-type int8
```

The CUDA 12 wheels and a standard `/usr/local/cuda` install are detected
automatically, so exported `LD_LIBRARY_PATH` is not required.

Apple Silicon and other machines run on CPU with `int8` (CTranslate2 does not
use Metal/MPS). When no CUDA device is visible, nexsub logs:

```text
WARNING: No CUDA device detected: running on CPU with int8 quantization.
CPU transcription is much slower; use a machine with a CUDA GPU for long files.
```

The selected device and compute type are stored in each transcript's metadata.
`nexsub info` and the UI header report the machine's detected devices and
libraries; the exact per-run selection appears in transcript metadata.

### Docker

CPU image:

```bash
docker build -t nexsub .
docker run --rm -p 7860:7860 -v nexsub-data:/data nexsub
```

GPU image (requires the NVIDIA Container Toolkit):

```bash
docker build -f Dockerfile.gpu -t nexsub:gpu .
docker run --rm --gpus all -p 7860:7860 -v nexsub-data:/data nexsub:gpu
```

Both images run the UI on port **7860** as a non-root user. The `/data` volume
holds outputs and the Hugging Face model cache, so models are not re-downloaded
on every container start.

```bash
# Password-protected deployment
docker run --rm -p 7860:7860 -v nexsub-data:/data \
  -e NEXSUB_UI_AUTH='alice:change-me' nexsub

# Run the CLI instead of the UI
docker run --rm -v "$PWD:/media" --entrypoint nexsub nexsub \
  transcribe /media/talk.mp4 -o /media/subs

# React studio (the image ships both interfaces; Gradio stays the default)
docker run --rm -p 8000:8000 -v nexsub-data:/data --entrypoint nexsub-web \
  nexsub --host 0.0.0.0 --port 8000 --no-browser
```

### Headless server

```bash
NEXSUB_RUNTIME=server nexsub-ui --host 0.0.0.0 --port 7860 --auth alice:change-me
```

Put nginx, Caddy, or another reverse proxy in front for TLS. The CLI works
unchanged over SSH, and `NEXSUB_OUTPUT_DIR` can point at a shared volume.

## How it works

```text
audio/video ──► engine (faster-whisper) ──► raw cues
                                             │
                                  segmenter (merge/split/timing)
                                             │
                         ┌───────────────────┴───────────────────┐
                         ▼                                       ▼
                 formats: SRT/VTT/TXT/JSON            optional translation
                         │                                       │
                         └──────────────► write ◄───────────────┘
                                             │
                                      optional ffmpeg burn-in
```

- **Engines** implement `Engine.transcribe()` and are imported lazily, so
  `import nexsub` never imports faster-whisper or Gradio.
- **Segmentation** merges neighbouring cues when the gap is ≤ `max_gap`, the
  combined text is ≤ `max_chars`, and the combined duration is ≤ `max_duration`.
  Long cues are split at word boundaries with timing distributed by character
  count. `max_duration` only limits merging and grouping: a cue is never
  shortened, so a single word stretched over a long pause keeps its real end
  and the audio stays covered by subtitles.
- **Formats** wrap SRT/VTT lines at 42 characters by default. Pass
  `line_length=None` to disable wrapping.
- **Safety rails** repair overlaps, drop empty cues, and renumber cues
  sequentially.

## Models

| Model | Relative speed | Notes |
| --- | --- | --- |
| `tiny` / `base` | fastest | Drafts and quick tests |
| `small` | balanced | Default |
| `medium` | slower | Better accuracy |
| `large-v3` | slowest | Best accuracy, GPU recommended |
| `distil-large-v3` | fast | English-focused distillation |

Model files are downloaded on first use into the Hugging Face cache. Set
`HF_HOME` to move the cache, or pass a local directory as `--model` to stay
offline.

## Configuration

| Variable | Purpose |
| --- | --- |
| `NEXSUB_OUTPUT_DIR` | Default output directory for the API/UI and for the CLI when `-o` is omitted (otherwise the input file's folder) |
| `NEXSUB_RUNTIME` | Override runtime detection: `colab`, `local`, or `server` |
| `NEXSUB_UI_AUTH` | Default `USER:PASSWORD` for `nexsub-ui` **and** `nexsub-web` |
| `NEXSUB_WEB_WORKERS` | Parallel web transcription workers (default: `1`, jobs run one at a time) |
| `NEXSUB_WEB_MAX_UPLOAD_MB` | Upload size limit for `nexsub-web` (default: `500`) |
| `NEXSUB_WEB_JOB_TTL` | Seconds before a finished web job's files are deleted (default: `3600`) |
| `NEXSUB_WEB_JOBS_DIR` | Where web uploads and outputs are stored (default: `NEXSUB_OUTPUT_DIR/web_jobs`) |
| `NEXSUB_WEB_MODEL` / `NEXSUB_WEB_DEVICE` | Defaults pre-selected in the web studio |
| `NEXSUB_CUDA_LIB_DIRS` | Extra CUDA library directories (`os.pathsep`-separated), searched before auto-detection |
| `HF_HOME` | Hugging Face cache location for downloaded models |
| `CUDA_VISIBLE_DEVICES` | Standard CUDA device selection |

## Output formats

| Format | Extension | Best for |
| --- | --- | --- |
| SubRip | `.srt` | Most players, editors, and video platforms |
| WebVTT | `.vtt` | HTML5 video and web players |
| Plain text | `.txt` | Transcripts and downstream text processing |
| JSON | `.json` | Pipelines needing timings, language, and metadata |

JSON includes cue IDs, start/end times, text, detected language, language
probability, duration, source path, and engine metadata. TXT can include
timestamps through the API (`nexsub.to_txt(transcript, timestamps=True)`).

## Project layout

```text
.
├── src/nexsub/
│   ├── __init__.py          # public exports
│   ├── api.py               # transcribe() and generate()
│   ├── cli.py               # `nexsub` entry point
│   ├── ui.py                # `nexsub-ui` Gradio app
│   ├── env.py               # Colab/local/server detection (only Colab-aware module)
│   ├── core/                # runtime-agnostic: no google.colab imports
│   │   ├── models.py        # Segment, Transcript
│   │   ├── transcribe.py    # orchestration
│   │   ├── segmenter.py     # merge/split/timing
│   │   ├── formats.py       # SRT/VTT/TXT/JSON
│   │   ├── translate.py     # optional, lazy deep-translator
│   │   ├── burn.py          # optional ffmpeg burn-in
│   │   └── device.py        # CUDA detection and CPU fallback
│   ├── engines/
│       ├── base.py          # Engine interface + lazy registry
│       └── faster_whisper.py
│   └── web/                 # FastAPI app, queue, auth, tunnel (optional)
│       ├── app.py           # REST + WebSocket endpoints
│       ├── store.py         # job queue, TTL cleanup
│       ├── cli.py           # `nexsub-web`
│       └── static/          # prebuilt React bundle (committed)
├── web/                     # React + Vite + TypeScript source
├── tests/                   # formats, segmentation, device, translation, burn, API, web
├── assets/nexsub-logo.svg   # README / docs banner
├── notebooks/nexsub_colab.ipynb
├── notebooks/nexsub_web_colab.ipynb
├── examples/python_api.py
├── Dockerfile               # CPU
├── Dockerfile.gpu           # CUDA 12
└── .github/workflows/ci.yml
```

## Development

```bash
git clone https://github.com/pabitra-senpai/nexsub.git
cd nexsub
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev,ui,translate,web]"

ruff check .
pytest
python -m build

# Frontend (rebuild the committed bundle after any UI change)
cd web
npm ci
npm test
npm run build          # writes ../src/nexsub/web/static/
npm run check-bundle   # verifies the committed bundle matches the sources
```

The test suite is CPU-only and downloads no models. It covers format rendering,
segmentation and timing, device selection, translation timing, ffmpeg filter
escaping, the API pipeline with a fake engine, the FastAPI endpoints with a
mocked transcriber, and frontend components with Vitest.

## Contributing

Issues and pull requests are welcome.

1. Open an issue for bugs or larger feature ideas.
2. Fork the repo and create a branch: `git checkout -b feature/my-change`.
3. Keep changes focused, add tests where it makes sense, and run `ruff check .`
   plus `pytest`.
4. Describe the user-visible change in your pull request.

Please do not commit media files, model weights, credentials, or generated
subtitles. `.gitignore` already covers common cases.

## Troubleshooting

**"No CUDA device detected: running on CPU with int8 quantization."**
Expected when no GPU is visible. CPU works but is slower. On NVIDIA systems,
install `nvidia-cublas-cu12` and `nvidia-cudnn-cu12==9.*`, then retry.

**`Library libcublas.so.12 is not found or cannot be loaded`**
CTranslate2 found a GPU but not the CUDA 12 runtime. nexsub probes
`nvidia-*-cu12` wheels and `/usr/local/cuda*`, preloads what it finds, and
retries on CPU with a warning if that fails. To stay on the GPU, install
`nvidia-cublas-cu12` and `nvidia-cudnn-cu12==9.*`, or point
`NEXSUB_CUDA_LIB_DIRS` at the directory that holds `libcublas.so.12`. Run
`nexsub info` to see what was detected.

**`open() got an unexpected keyword argument 'metadata_errors'`**
This is a PyAV 19 / faster-whisper 1.2.1 incompatibility while decoding audio.
nexsub pins `av<19`; upgrade nexsub (the install cell uses `--upgrade`) or run
`pip install "av<19"`, then restart the kernel/session.

**`ffmpeg was not found on PATH`**
Burn-in needs the system binary: `apt install ffmpeg`, `brew install ffmpeg`, or
the Docker image. Transcription itself does not need it.

**Translation errors or rate limits**
Install the extra (`pip install "nexsub[translate] @ git+https://github.com/pabitra-senpai/nexsub.git"`), check network
access, and retry. Failed cues keep their original text. If every cue fails,
nexsub raises an error instead of writing untranslated output silently.

**The first run is slow**
The model is downloading. Later runs reuse the cache; mount `/data` in Docker or
set `HF_HOME` to keep it.

**GPU runs out of memory**
Use a smaller model (`small` or `base`), a shorter input, or
`--compute-type int8_float16`.

**Wrong language detected**
Pass `--language` with an ISO-639-1 code. For translation, also check the target
code (`--translate bn`, `--translate en`, …).

**The UI share link does not open**
`--share` needs outbound access to Gradio's tunnel service. On restricted
networks, use `--host 0.0.0.0` behind your own reverse proxy instead.

**Subtitles look like one long line**
SRT/VTT wrapping defaults to 42 characters per line. Adjust cue length with
`--max-chars`, or call `nexsub.to_srt(transcript, line_length=None)` to disable
wrapping entirely.

## Security and privacy

- **Basic auth is not encryption.** Use HTTPS (a reverse proxy or a private
  network) whenever `--auth` is enabled over a public network.
- **No telemetry.** nexsub does not include analytics or call home.
- **Local processing.** Audio/video stays on the machine; model downloads come
  from Hugging Face.
- **Translation leaves the machine.** With `--translate`, cue text is sent to
  the Google web endpoint used by deep-translator. Skip translation for
  sensitive content, and check the provider's terms.
- **Secrets belong in environment variables** (`NEXSUB_UI_AUTH`), not in commits
  or Dockerfiles. The Docker images run as a non-root user.
- **Web uploads are stored per job** under a random ID and deleted after
  `NEXSUB_WEB_JOB_TTL`. Downloads are resolved only from that job's own folder;
  upload types and sizes are validated, and job creation is rate-limited.
  `--share` uses a Cloudflare tunnel with **no password** unless
  `NEXSUB_UI_AUTH` is set — treat that URL as public.

## Limitations

- No speaker diarization or word-level karaoke output.
- Whisper can hallucinate text on silence or music; VAD (on by default) reduces
  this.
- Whisper's built-in `--task translate` only produces English. Use
  `--translate LANG` for other targets.
- Translation uses an unofficial web endpoint and may hit rate limits.
- Burn-in re-encodes the video with libx264 (audio is copied).
- GPU transcription needs a matching NVIDIA driver and CUDA 12 libraries.

## Acknowledgements

nexsub stands on excellent open-source work:

- [OpenAI Whisper](https://github.com/openai/whisper) for the models.
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and
  [CTranslate2](https://github.com/OpenNMT/CTranslate2) for fast inference.
- [Gradio](https://www.gradio.app/) for the web UI.
- [FFmpeg](https://ffmpeg.org/) for burn-in and media handling.
- [deep-translator](https://github.com/nidhaloff/deep-translator) for optional
  translation.

## Author

Created and maintained by **[Pabitra (@pabitra-senpai)](https://github.com/pabitra-senpai)**.

If nexsub saves you time, a ⭐ on the repository helps others find it.

## License

[MIT](LICENSE) © 2026 Pabitra
