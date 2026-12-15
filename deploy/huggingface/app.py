"""Hugging Face Space entry point for nexsub's Gradio UI.

Copy this file (and requirements.txt) to the root of a Gradio SDK Space.
See README.md in this folder for the full walkthrough.
"""

from __future__ import annotations

import os

from nexsub.ui import build_ui, parse_auth

demo = build_ui()

if __name__ == "__main__":
    auth = os.environ.get("NEXSUB_UI_AUTH")
    demo.launch(
        server_name="0.0.0.0",
        server_port=int(os.environ.get("PORT", "7860")),
        auth=parse_auth(auth) if auth else None,
        share=False,
        show_error=True,
    )
