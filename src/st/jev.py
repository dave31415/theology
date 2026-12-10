"""TypeSafe (Jev) client for the experimental search work: topic tagging and reranking.

The API key is taken from, in order:
  1. the TYPESAFE_API_KEY environment variable (the SDK's own convention);
  2. the file named by TYPESAFE_API_KEY_FILE;
  3. ~/.config/jev/api_key.txt.
It is never stored in the repo. The SDK (typesafe-sdk) is a regular dependency: `uv sync`.
"""

from __future__ import annotations

import os
from pathlib import Path

from st.errors import NotReady

DEFAULT_KEY_FILE = Path.home() / ".config" / "jev" / "api_key.txt"


def api_key() -> str:
    if key := os.environ.get("TYPESAFE_API_KEY", "").strip():
        return key
    path = Path(os.environ.get("TYPESAFE_API_KEY_FILE") or DEFAULT_KEY_FILE).expanduser()
    try:
        key = path.read_text().strip()
    except FileNotFoundError:
        raise NotReady(f"No TypeSafe API key: set TYPESAFE_API_KEY or put the key in {path}") from None
    if not key:
        raise NotReady(f"TypeSafe API key file is empty: {path}")
    return key


def client(**kw):
    try:
        # Here, not at the top: slow to import, only needed to ask Jev, and it may not be installed.
        from typesafe_sdk import TypeSafeClient  # noqa: PLC0415
    except ImportError:
        raise NotReady("TypeSafe SDK not installed: run `uv sync`") from None
    return TypeSafeClient(api_key=api_key(), **kw)
