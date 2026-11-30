"""One Agent SDK session per browser chat, run exactly as study mode runs in the terminal.

The session starts in study/ and loads that folder's project settings. So study/CLAUDE.md, the
research-question skill, the permissions (only `uv run st …`) and the Stop hook that saves the
conversation to conversations/ all apply unchanged.

ask() yields plain dict events for the browser:
  {"type": "text", "text": ...}          a piece of the reply as it streams
  {"type": "reset"}                      the text so far was a progress note before a lookup
  {"type": "activity", "label", "tool", "detail"}   a tool call (label is for regular users)
  {"type": "result", "detail"}           the start of a tool's output (for the details view)
  {"type": "done", "answer", "read", "cost_usd", "error", "cached", "conversation"}   the final
      answer, Sources linked; cached is "all" if every API call came from the response cache,
      "some" or "none"; conversation is the Claude Code session ID, which can be resumed later
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import time
import uuid
from pathlib import Path

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, ClaudeSDKClient,
                              PermissionResultDeny, ResultMessage, StreamEvent, TextBlock,
                              ToolResultBlock, ToolUseBlock, UserMessage)

from st.errors import NotFound, NotReady
from st.paths import ROOT
from st.index import query as Q
from theo import llmcache, usage
from theo.prefs import Prefs, prompt_addition
from theo.links import activity, cited_ids, link_sources, read_ids

STUDY_DIR = ROOT / "study"
IDLE_SECONDS = 60 * 60


async def _deny(tool_name, tool_input, context):
    """Anything the study settings don't already allow is refused; there is nobody to ask."""
    return PermissionResultDeny(message="Study mode only allows `uv run st` commands.")


def _options(sid: str, resume: str | None = None, append: str = "") -> ClaudeAgentOptions:
    port = os.environ.get("THEO_PORT", "8000")
    return ClaudeAgentOptions(
        env={"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}/llm/{sid}",
             # Study mode has no use for the repo's git status, and it changes the prompt.
             "CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS": "1"},
        cwd=STUDY_DIR,
        setting_sources=["project", "local"],
        # The reader's answer preferences (theo.prefs) are appended to the study prompt.
        system_prompt={"type": "preset", "preset": "claude_code", **({"append": append} if append else {})},
        tools=["Bash", "Read", "Skill"],
        can_use_tool=_deny,
        include_partial_messages=True,
        model=os.environ.get("THEO_MODEL") or None,
        resume=resume,
    )


def _db():
    try:
        return Q.connect()
    except NotReady:
        return None


def _cite(db):
    return (lambda nid: Q.cite(db, nid)) if db else None


def _tool_result_text(block: ToolResultBlock) -> str:
    c = block.content
    if isinstance(c, str):
        return c
    return "\n".join(x.get("text", "") for x in (c or []) if isinstance(x, dict))


class Session:
    def __init__(self, resume: str | None = None, prefs: Prefs | None = None) -> None:
        """resume: a Claude Code session ID to continue (its earlier turns are the context)."""
        self.id = uuid.uuid4().hex
        self.resumed = resume
        self.conversation: str | None = resume
        self.prefs = prefs
        # Appended to the study prompt: the reader's preferences, and the hidden usage report.
        append = "\n\n".join(x for x in (prompt_addition(prefs),
                                          usage.INSTRUCTION if usage.report_enabled() else "") if x)
        self.client = ClaudeSDKClient(options=_options(self.id, resume, append))
        self.lock = asyncio.Lock()
        self.connected = False
        self.last_used = time.monotonic()
        self.questions: list[str] = []
        self.busy = False          # claimed by the API before a reply starts streaming
        self.interrupted = False   # Stop was pressed during the current turn
        self.dirty = False         # a turn was abandoned midway; its leftovers must be drained
        self.cost_total = 0.0      # Claude Code reports the chat's running cost; we report per turn
        self.user = None           # set by Sessions.new

    async def close(self) -> None:
        llmcache.stats.forget(self.id)
        if self.connected:
            try:
                await self.client.disconnect()
            finally:
                self.connected = False

    async def interrupt(self) -> None:
        self.interrupted = True
        if self.connected:
            await self.client.interrupt()

    async def _drain(self) -> None:
        """Finish off a turn that was abandoned (the browser left mid-reply), so its remaining
        messages aren't read as the next turn's."""
        with contextlib.suppress(Exception):
            await self.client.interrupt()
            async for _ in self.client.receive_response():
                pass
        self.dirty = False

    async def ask(self, text: str, refresh: bool = False):
        """refresh: skip the response cache for this turn (fresh answers replace the cached ones)."""
        async with self.lock:
            try:
                async for ev in self._ask(text, refresh):
                    yield ev
            finally:
                self.busy = False

    async def _ask(self, text: str, refresh: bool):
        self.last_used = time.monotonic()
        self.interrupted = False
        if self.dirty:
            await self._drain()
        self.questions.append(text)
        llmcache.stats.start_turn(self.id, bypass=refresh)
        if not self.connected:
            await self.client.connect()
            self.connected = True
        db = _db()
        commands: list[str] = []
        answer: list[str] = []
        calls: dict[str, str] = {}             # tool_use id -> Bash command
        outputs: list[tuple[str, str]] = []    # (command, output) for the usage log
        hide = usage.StreamFilter()            # keeps the usage block out of the stream
        cost, error = None, None
        await self.client.query(text)
        self.dirty = True          # until the whole response has been read
        async for msg in self.client.receive_response():
            if isinstance(msg, StreamEvent):
                ev = msg.event
                if (msg.parent_tool_use_id is None and ev.get("type") == "content_block_delta"
                        and ev.get("delta", {}).get("type") == "text_delta"):
                    shown = hide.feed(ev["delta"]["text"])
                    if shown:
                        yield {"type": "text", "text": shown}
            elif isinstance(msg, AssistantMessage):
                for b in msg.content:
                    if isinstance(b, ToolUseBlock):
                        if b.name == "Bash":
                            commands.append(b.input.get("command", ""))
                            calls[b.id] = b.input.get("command", "")
                        if msg.parent_tool_use_id is None:
                            answer = []            # text before a lookup is a progress note
                            hide.reset()
                            yield {"type": "reset"}
                        yield {"type": "activity", "tool": b.name,
                               "label": activity(b.name, b.input, _cite(db)),
                               "detail": b.input.get("command") or b.input.get("file_path")
                               or b.input.get("skill") or str(b.input)}
                    elif isinstance(b, TextBlock) and msg.parent_tool_use_id is None:
                        if b.text.strip():
                            answer.append(b.text.strip())
            elif isinstance(msg, UserMessage) and isinstance(msg.content, list):
                for b in msg.content:
                    if isinstance(b, ToolResultBlock):
                        output = _tool_result_text(b)
                        if b.tool_use_id in calls:
                            outputs.append((calls[b.tool_use_id], output))
                        yield {"type": "result", "detail": output[:600]}
            elif isinstance(msg, ResultMessage):
                self.conversation = msg.session_id or self.conversation
                if msg.total_cost_usd is not None:   # a running total for the whole chat
                    cost = max(0.0, msg.total_cost_usd - self.cost_total)
                    self.cost_total = msg.total_cost_usd
                if msg.is_error:
                    error = msg.result or msg.subtype
        self.dirty = False
        self.last_used = time.monotonic()
        cached = llmcache.stats.summary(self.id)
        tail = hide.flush()
        if tail:
            yield {"type": "text", "text": tail}
        shown_answer, report = usage.split_report("\n\n".join(answer))
        if outputs and cached != "all":            # a replay from the cache was logged the first time
            try:
                usage.record(conversation=self.conversation, question=text,
                             prefs=self.prefs.model_dump() if self.prefs else None,
                             cost=None if cost is None else max(0.0, cost), answer=shown_answer,
                             report=report, calls=outputs, commands=commands)
            except Exception as e:                  # logging must never break an answer
                print(f"usage log failed: {e!r}")
        if cached == "all":
            cost = 0.0          # Claude Code prices replayed responses as if they were new
        yield {"type": "done", "cost_usd": cost, "error": error, "cached": cached,
               "conversation": self.conversation,
               **_finish(shown_answer, commands, db)}


def _finish(answer: str, commands: list[str], db) -> dict:
    """Link the Sources bullets, and list the passages read, each with its source line."""
    if not db:
        return {"answer": answer, "read": []}
    lines: dict[str, str] = {}
    for nid in cited_ids(commands) + read_ids(commands):
        try:
            lines[nid] = Q.source_line(db, nid)
        except NotFound:               # unknown node ID: nothing to link
            pass
    read = [{"id": nid, "line": lines[nid]} for nid in read_ids(commands) if nid in lines]
    return {"answer": link_sources(answer, lines), "read": read}


class Sessions:
    """Live chat sessions, closed after an hour idle."""

    def __init__(self) -> None:
        self.by_id: dict[str, Session] = {}

    def new(self, resume: str | None = None, prefs: Prefs | None = None, user=None) -> Session:
        s = Session(resume, prefs)
        s.user = user              # a theo.accounts.User; only they can use this chat
        self.by_id[s.id] = s
        return s

    def get(self, sid: str) -> Session | None:
        return self.by_id.get(sid)

    async def drop(self, sid: str) -> None:
        s = self.by_id.pop(sid, None)
        if s:
            await s.close()

    async def reap(self) -> None:
        now = time.monotonic()
        for sid, s in list(self.by_id.items()):
            if now - s.last_used > IDLE_SECONDS and not s.lock.locked():
                del self.by_id[sid]
                await s.close()

    async def close_all(self) -> None:
        for s in list(self.by_id.values()):
            await s.close()
        self.by_id.clear()


def conversations_dir() -> Path:
    from st.conversation import CONV_DIR
    return CONV_DIR


def saved_sessions() -> dict[str, str]:
    """Claude Code session ID -> saved conversation file name (kept by the Stop hook)."""
    from st.conversation import SESSIONS
    try:
        return json.loads(SESSIONS.read_text())
    except (OSError, ValueError):
        return {}


def resumable(session_id: str) -> bool:
    """A session can be continued if it was saved as a conversation and its transcript exists."""
    from claude_agent_sdk import get_session_info
    if session_id not in saved_sessions():
        return False
    try:
        return get_session_info(session_id, directory=str(STUDY_DIR)) is not None
    except Exception:
        return False
