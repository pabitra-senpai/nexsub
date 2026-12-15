"""Optional ZeroGPU variant of the Space entry point.

ZeroGPU runs decorated functions on a GPU on demand. Enable ZeroGPU in the
Space settings, then use this file instead of app.py (rename it to app.py).

This is experimental: nexsub's UI builds its callback internally, so we patch
the module-level generate() before building the UI. If the Space has no GPU
quota, fall back to the plain app.py.
"""

from __future__ import annotations

import os

import spaces  # provided by the Hugging Face Spaces runtime
import nexsub.ui as ui

_original_generate = ui.generate


@spaces.GPU(duration=120)
def _gpu_generate(*args, **kwargs):
    return _original_generate(*args, **kwargs)


ui.generate = _gpu_generate

demo = ui.build_ui()

if __name__ == "__main__":
    auth = os.environ.get("NEXSUB_UI_AUTH")
    demo.launch(
        server_name="0.0.0.0",
        server_port=int(os.environ.get("PORT", "7860")),
        auth=ui.parse_auth(auth) if auth else None,
        share=False,
        show_error=True,
    )
