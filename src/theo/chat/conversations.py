"""The conversations saved on disk (by the Stop hook: st.conversation), and whether one can be
continued."""

from __future__ import annotations

import json
from pathlib import Path

from claude_agent_sdk import get_session_info

from st import conversation
from theo.chat.options import STUDY_DIR


def conversations_dir() -> Path:
    return conversation.CONV_DIR


def saved_sessions() -> dict[str, str]:
    """Claude Code session ID -> saved conversation file name (kept by the Stop hook)."""
    try:
        return json.loads(conversation.SESSIONS.read_text())
    except (OSError, ValueError):
        return {}


def resumable(session_id: str) -> bool:
    """A session can be continued if it was saved as a conversation and its transcript exists."""
    if session_id not in saved_sessions():
        return False
    try:
        return get_session_info(session_id, directory=str(STUDY_DIR)) is not None
    except Exception:
        return False
