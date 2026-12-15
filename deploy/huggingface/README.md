# Deploy nexsub on Hugging Face Spaces (free)

`nexsub` is a Gradio app, so it runs directly on Hugging Face Spaces. Follow the
steps below.

## 1. Create a new Space

1. Go to https://huggingface.co/new-space
2. **Owner**: your account · **Space name**: any name you like
3. **Select the SDK**: `Gradio` · **Visibility**: Public or Private
4. Click **Create Space**

## 2. Add the files

In the Space's **Files** tab, use `Add file` → `Create a new file` to add these
two files at the root:

- `requirements.txt` — copy the contents of `requirements.txt` from this folder
- `app.py` — copy the contents of `app.py` from this folder

Or use git:

```bash
git clone https://huggingface.co/spaces/<your-id>/<space-name>
cp deploy/huggingface/app.py deploy/huggingface/requirements.txt <space-name>/
cd <space-name>
git add . && git commit -m "Deploy nexsub" && git push
```

The Space builds automatically, and after a short while the UI is available at:

`https://huggingface.co/spaces/<your-id>/<space-name>`

## 3. Password protection (optional)

In Space Settings → **Repository secrets**, add a new secret:

| Name | Value |
| --- | --- |
| `NEXSUB_UI_AUTH` | `user:your-strong-password` |

`app.py` reads it and passes it to Gradio's `auth` through
`nexsub.ui.parse_auth()`. Without the secret, the UI stays public.

## Using the Docker SDK instead

Select **Docker** as the SDK when creating the Space, and place these three
files at the root: `Dockerfile`, `requirements.txt`, and `app.py`.

## GPU (optional)

- **Easiest:** In Space Settings → Hardware, select a GPU (T4/A10G; paid). No
  code changes are needed — faster-whisper discovers CUDA automatically.
- **Free ZeroGPU (experimental):** Enable ZeroGPU for the Space, then copy
  `app_zerogpu.py` over `app.py`. It wraps `generate()` with `@spaces.GPU` so
  inference runs on demand on a GPU. If there is no GPU quota, go back to the
  plain `app.py`.
- In free CPU mode, `int8` quantization is used — small files work fine, but
  long videos are slow.

## Things to keep in mind

- The first run downloads the Whisper model into the Hugging Face cache
  (a few hundred MB).
- A free Space sleeps after 48 hours of inactivity; the next hit wakes it up
  (cold start).
- Output files are created inside the Space — download them from the UI;
  long-term storage is not guaranteed.
- Translation (`nexsub[translate]`) sends cue text over the internet — leave it
  off for sensitive content.

## Troubleshooting

- If the build fails, check the `git+` line in `requirements.txt`; if needed,
  retry with `pip install --upgrade "nexsub[ui] @ git+..."` in the Space.
- If the UI does not open, check the **Logs** tab; set `NEXSUB_RUNTIME=server`
  as an environment variable in the Space if needed.
- Burn-in (`--burn` / the UI checkbox) needs `ffmpeg`, which is installed in
  the provided `Dockerfile`.

---

Main project: https://github.com/pabitra-senpai/nexsub
