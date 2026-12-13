# nexsub

[![CI](https://github.com/pabitra-senpai/nexsub/actions/workflows/ci.yml/badge.svg)](https://github.com/pabitra-senpai/nexsub/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

**Subtitles from audio and video, powered by [faster-whisper](https://github.com/SYSTRAN/faster-whisper).**

nexsub is a Python package with a CLI, a Gradio web UI, and a small Python API.
It writes SRT, WebVTT, TXT, and JSON; cleans up Whisper's cue timing; optionally
translates subtitles; and can burn them into a video with ffmpeg.

Google Colab is **one supported runtime, not a dependency**. The same wheel runs
on a laptop, in a container, and on a headless server. Colab-specific code is
confined to [`src/nexsub/env.py`](src/nexsub/env.py) and the
[Colab notebook](notebooks/nexsub_colab.ipynb).

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pabitra-senpai/nexsub/blob/main/notebooks/nexsub_colab.ipynb)

---

## Features

- **Default engine: faster-whisper** with a small engine interface for adding others.
- **Automatic device selection** — CUDA when available, otherwise CPU with int8
  quantization and a clear warning.
- **Readable cues** — long Whisper segments are split at word boundaries with
  proportional timing; short fragments are merged.
- **Four formats** — SRT, WebVTT, TXT, and JSON, with language metadata.
- **Optional translation** via `nexsub[translate]` that preserves cue timing.
- **Optional burn-in** via the system `ffmpeg` binary.
- **Three entry points** — `nexsub` (CLI), `nexsub-ui` (web UI with optional
  password), and `import nexsub` (Python API).
- **Portable** — CPU and GPU Docker images, a thin Colab notebook, and CI tests.
- **No hardcoded paths, media, or secrets.**

## Install

nexsub is installed from this repository (a PyPI release is not published yet):

```bash
python -m pip install "nexsub[ui] @ git+https://github.com/pabitra-senpai/nexsub.git"
```

### Extras

| Extra | Adds | Install |
| --- | --- | --- |
| `ui` | Gradio web UI (`nexsub-ui`) | `pip install "nexsub[ui] @ git+…"` |
| `translate` | Per-cue translation via deep-translator | `pip install "nexsub[translate] @ git+…"` |
| `dev` | pytest, ruff, build | `pip install -e ".[dev]"` |

Combine extras with commas: `"nexsub[ui,translate] @ git+…"`.

### From a clone

```bash
git clone https://github.com/pabitra-senpai/nexsub.git
cd nexsub
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[ui,translate]"
```

Python 3.10 or newer is required. System **ffmpeg is only needed for burn-in**;
decoding is handled by faster-whisper's own bundled libraries.

## Quick start

```bash
# Write talk.srt next to the input
nexsub transcribe talk.mp4

# Several formats into a folder
nexsub transcribe talk.mp4 -f srt,vtt,txt,json -o subs/

# Force a language and a larger model
nexsub transcribe interview.m4a --model medium --language en

# Translate the cues to Bengali (needs the translate extra)
nexsub transcribe talk.mp4 --translate bn

# Burn subtitles into a copy of the video (needs ffmpeg)
nexsub transcribe talk.mp4 --burn

# Show runtime, CUDA, ffmpeg, and output-directory information
nexsub info
nexsub info --json
```

CLI output is script-friendly: written file paths are printed to stdout, one per
line, while progress goes to stderr. Use `-q` to silence progress and `-v` for
debug logs.

### CLI options

| Option | Default | Description |
| --- | --- | --- |
| `--model` | `small` | Whisper model name or local path (`tiny`, `base`, `small`, `medium`, `large-v3`, `distil-large-v3`, …) |
| `--language` | auto | ISO-639-1 code (`en`, `bn`, `hi`, …) or `auto` |
| `--task` | `transcribe` | `transcribe`, or Whisper's `translate` (English output) |
| `--device` | `auto` | `auto`, `cpu`, or `cuda` |
| `--compute-type` | `auto` | `int8`, `float16`, `float32`, … (auto: float16 on CUDA, int8 on CPU) |
| `--beam-size` | `5` | Beam search width |
| `--no-vad` | off | Disable voice activity detection |
| `--initial-prompt` | – | Hint text for names and terminology |
| `--max-chars` | `84` | Maximum characters per cue |
| `--max-duration` | `7` | Maximum cue duration in seconds when merging |
| `--no-merge` | off | Keep short adjacent cues separate |
| `-f, --format` | `srt` | Comma-separated: `srt`, `vtt`, `txt`, `json` |
| `-o, --output-dir` | input's folder | Where subtitle files are written |
| `--translate LANG` | off | Translate cues after transcription |
| `--burn` | off | Burn an SRT into the input video |
| `--font-size` | ffmpeg default | Burn-in font size |
| `-q / -v` | off | Quiet progress / debug logging |

## Web UI

```bash
nexsub-ui
```

Open <http://127.0.0.1:7860>, upload a file, choose model/language/formats, and
download the results.

```bash
# Expose on a server, with basic auth
nexsub-ui --host 0.0.0.0 --port 7860 --auth alice:correct-horse-battery-staple

# Or keep the password out of shell history
export NEXSUB_UI_AUTH='alice:correct-horse-battery-staple'
nexsub-ui --host 0.0.0.0

# Public Gradio tunnel (no port forwarding)
nexsub-ui --share
```

Put TLS and rate limiting in front of a public deployment (Caddy, nginx, or a
platform proxy). `--share` uses Gradio's tunnel and is not a substitute for auth.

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

Run the whole pipeline and get every output path:

```python
result = nexsub.generate(
    "talk.mp4",
    output_dir="subs",
    formats=["srt", "vtt"],
    translate_to=None,  # e.g. "bn" with nexsub[translate]
    burn=False,
    model="small",
    on_progress=lambda fraction, message: print(f"{fraction:0.0%} {message}"),
)

for fmt, path in result.files.items():
    print(fmt, path)
print(result.burned_video)
```

Reuse one loaded model across files:

```python
from nexsub.core.transcribe import Transcriber
from nexsub.engines.base import create_engine

with Transcriber(create_engine("faster-whisper", model_size="small")) as transcriber:
    first = transcriber.transcribe("one.mp4")
    second = transcriber.transcribe("two.mp4")
```

`Transcriber` closes the engine on exit. A pre-built engine passed to
`nexsub.transcribe(..., engine=engine)` stays owned by the caller.

## Runtime guides

### Colab

1. Open [notebooks/nexsub_colab.ipynb](https://colab.research.google.com/github/pabitra-senpai/nexsub/blob/main/notebooks/nexsub_colab.ipynb).
2. Select **Runtime → Change runtime type → T4 GPU** (optional; CPU works).
3. Run the install cell, then the launch cell. A public Gradio link is printed.

The notebook is deliberately thin: it `pip install`s this package and calls
`nexsub.ui.launch(share=True)`. Outputs go to `/content/nexsub_outputs`; set
`NEXSUB_OUTPUT_DIR=/content/drive/MyDrive/nexsub` after mounting Drive to keep
them.

### Local machine

```bash
# CPU (automatic)
nexsub transcribe talk.mp4

# NVIDIA GPU: install CUDA 12 libraries, then nexsub detects them
pip install nvidia-cublas-cu12 nvidia-cudnn-cu12==9.*
nexsub transcribe talk.mp4 --device cuda

# Apple Silicon and other machines run on CPU with int8
nexsub transcribe talk.mp4
```

When no CUDA device is visible, nexsub logs a warning and uses CPU int8. The
selection is recorded in the transcript metadata (`device`, `compute_type`) and
shown in `nexsub info` and the UI header.

### Docker

CPU:

```bash
docker build -t nexsub .
docker run --rm -p 7860:7860 -v nexsub-data:/data nexsub
```

GPU (requires the NVIDIA Container Toolkit):

```bash
docker build -f Dockerfile.gpu -t nexsub:gpu .
docker run --rm --gpus all -p 7860:7860 -v nexsub-data:/data nexsub:gpu
```

Both images run the web UI on port 7860 as a non-root user. `/data` holds
outputs and the Hugging Face model cache, so a named volume avoids re-downloads.
Protect a public deployment:

```bash
docker run --rm -p 7860:7860 -v nexsub-data:/data \
  -e NEXSUB_UI_AUTH='alice:change-me' nexsub
```

### Headless server

```bash
NEXSUB_RUNTIME=server nexsub-ui --host 0.0.0.0 --port 7860 --auth alice:change-me
```

Use a reverse proxy for TLS. The CLI works unchanged over SSH, and
`NEXSUB_OUTPUT_DIR` can point at a shared volume.

## How it works

```
audio/video ──► engine (faster-whisper) ──► raw cues
                                             │
                                  segmenter (merge/split/timing)
                                             │
                         ┌───────────────────┴───────────────────┐
                         ▼                                       ▼
                 formats: SRT/VTT/TXT/JSON            optional translate
                         │                                       │
                         └──────────────► write ◄───────────────┘
                                             │
                                      optional ffmpeg burn-in
```

- **Engines** implement `Engine.transcribe()` and are loaded lazily, so importing
  nexsub does not import faster-whisper.
- **Segmentation** merges cues when the gap is ≤ 0.75 s, the combined text is
  ≤ `max_chars`, and the combined duration is ≤ `max_duration`. Long cues are
  split at word boundaries with timing distributed by character count.
- **Formats** wrap SRT/VTT lines at 42 characters by default; pass
  `line_length=None` to `nexsub.dumps()` for unwrapped output.
- **Safety rails** — overlapping cues are repaired, empty cues are dropped, and
  cue numbering is sequential.

### Models and speed

| Model | Relative speed | Notes |
| --- | --- | --- |
| `tiny` / `base` | fastest | Drafts, quick tests |
| `small` | balanced | Default |
| `medium` | slower | Better accuracy |
| `large-v3` | slowest | Best accuracy, GPU recommended |
| `distil-large-v3` | fast | English-focused distillation |

Model files are downloaded on first use into the Hugging Face cache (`HF_HOME`
overrides the location). Pass a local directory as `--model` to stay offline.

## Configuration

| Variable | Purpose |
| --- | --- |
| `NEXSUB_OUTPUT_DIR` | Default output directory (CLI `-o` and API `output_dir` win) |
| `NEXSUB_RUNTIME` | Override runtime detection: `colab`, `local`, or `server` |
| `NEXSUB_UI_AUTH` | Default `USER:PASSWORD` for `nexsub-ui` |
| `HF_HOME` | Hugging Face cache location for downloaded models |
| `CUDA_VISIBLE_DEVICES` | Standard CUDA device selection |

## Project layout

```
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
│   └── engines/
│       ├── base.py          # Engine interface + lazy registry
│       └── faster_whisper.py
├── tests/                   # formats, segmentation, device, translation, burn
├── notebooks/nexsub_colab.ipynb
├── examples/python_api.py
├── Dockerfile               # CPU
├── Dockerfile.gpu           # CUDA 12
└── .github/workflows/ci.yml
```

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,ui,translate]"

ruff check .
pytest
python -m build
```

The test suite is CPU-only and downloads no models: format rendering,
segmentation, device selection, translation timing, and ffmpeg filter escaping
are all unit-tested.

## Limitations

- Translation uses the unofficial Google web endpoint through `deep-translator`;
  long files may hit rate limits. Failed cues keep their original text.
- Whisper's built-in `--task translate` only produces English. Use
  `--translate LANG` for other targets.
- No speaker diarization or word-level karaoke output.
- Burn-in re-encodes the video with libx264 (audio is copied).
- GPU transcription requires a matching NVIDIA driver and CUDA 12 libraries.

## Troubleshooting

**"No CUDA device detected: running on CPU with int8 quantization."**
Expected when no GPU is visible. CPU works but is slower; on NVIDIA systems
install `nvidia-cublas-cu12` and `nvidia-cudnn-cu12==9.*`, then retry.

**`Could not load library libcudnn_ops.so` or `libcublas.so`**
The CUDA runtime libraries are missing or mismatched. Install the pip wheels
above, use `Dockerfile.gpu`, or select `--device cpu`.

**`ffmpeg was not found on PATH`**
Burn-in needs the system binary: `apt install ffmpeg`, `brew install ffmpeg`, or
use the Docker image. Transcription itself does not need it.

**Translation errors / rate limits**
Install the extra (`pip install "nexsub[translate]"`), check network access, and
retry. Per-cue failures fall back to the original text; if every cue fails,
nexsub raises an error.

**The first run is slow**
The model is downloading. Later runs reuse the cache; mount `/data` in Docker or
set `HF_HOME` to keep it.

## License

[MIT](LICENSE) © 2026 Pabitra Sen
