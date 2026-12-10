"""One Agent SDK session per browser chat, run exactly as study mode runs in the terminal.

The session starts in study/ and loads that folder's project settings. So study/CLAUDE.md, the
research-question skill, the permissions (only `uv run st …`) and the Stop hook that saves the
conversation to conversations/ all apply unchanged.

ask() yields plain dict events for the browser:
  {"type": "text", "text": ...}          a piece of the reply as it streams
  {"type": "reset"}                      the text so far was a progress note before a lookup
  {"type": "activity", "label", "tool", "detail"}   a tool call (label is for regular users)
  {"type": "result", "detail"}           the start of a tool's output (for the details view)
  {"type": "done", "answer", "read", "cost_usd", "error", "cached", "conversation", "settings"}
      the final answer, Sources linked; cached is "all" if every API call came from the response
      cache, "some" or "none"; conversation is the Claude Code session ID, which can be resumed
      later; settings is the reader's settings for this chat, in words ([[name, value], ...]);
      saved is False if the conversation should have been saved and wasn't (None: no save was due)

Every answer's outcome is recorded (theo.costs.record_answer: the owner's admin page) and logged
(theo.log), with its chat and Claude Code session, including answers that fail with an exception.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
import uuid
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    PermissionResultDeny,
    ResultMessage,
    StreamEvent,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    get_session_info,
)

from st import catalog, conversation, licence
from st import settings as st_settings
from st.errors import NotFound, NotReady
from st.index import query as Q
from st.paths import ROOT
from theo import config
from theo.llm import costs, llmcache
from theo.chat import usage
from theo.llm.llmproxy import Proxy
from theo import log as theo_log
from theo.chat.links import activity, cited_ids, link_sources
from theo.reader.prefs import Prefs, describe, prompt_addition

STUDY_DIR = ROOT / "study"
# An idle chat's Claude Code process is shut down after SUSPEND_SECONDS and started again, from its
# transcript, when the reader next asks; the chat itself is forgotten after IDLE_SECONDS.
SUSPEND_SECONDS = config.SUSPEND_MINUTES * 60
IDLE_SECONDS = 12 * 60 * 60
# After an answer, how long to wait for the Stop hook to have saved the conversation.
SAVE_WAIT = 3.0

log = logging.getLogger("theo.agent")


READER = """# Who you are answering

The reader is a member of the church using Theo, not a developer. Answer in the terms of the
library and its books only: never mention commands, tools, node IDs, files, the index, Claude Code,
or how Theo works inside. If something can't be found, say so plainly ("the library has nothing on
this") rather than describing the search. Cite as usual."""


def alternatives_note(hidden: frozenset[str]) -> str:
    """For a chat that can't see some works: which public-domain texts stand in for them, so the
    study instructions' examples (`st read wcf.11.1`) still lead somewhere, and which works named
    in the instructions aren't here at all (Grudem, Bavinck), so the agent doesn't go looking."""
    pairs = [(e.alternative_to, wid) for wid, e in catalog.entries().items()
             if e.alternative_to in hidden and wid not in hidden]
    replaced = {a for a, _ in pairs}
    entries = catalog.entries()
    # A work hidden only as a duplicate of one this chat sees (the owner's 1647 Westminster texts,
    # beside the PCA's) isn't missing: listing it would tell the agent the Westminster Standards
    # aren't here at all.
    duplicates = {w for w in hidden if entries.get(w) and entries[w].alternative_to
                  and entries[w].alternative_to not in hidden}
    missing = [catalog.work(w).display for w in sorted(hidden - replaced - duplicates) if entries.get(w)]
    if not pairs and not missing:
        return ""
    out = ["# Texts in this library"]
    if pairs:
        lines = [f"- `{a}` → `{b}` ({catalog.work(b).display})" for a, b in pairs]
        out.append("Some works named in these instructions aren't available here; use the text listed in "
                   "their place, with the same numbering (`" + pairs[0][0] + ".11.1` → `" + pairs[0][1]
                   + ".11.1`):\n" + "\n".join(lines))
    if missing:
        out.append("These works named in these instructions aren't in this library at all: "
                   + "; ".join(missing) + ". Don't search for them or cite them. If the reader asks for "
                   "one, say it isn't available here and answer from the library's other books.")
    return "\n\n".join(out)


async def _deny(tool_name, tool_input, context):
    """Anything the study settings don't already allow is refused; there is nobody to ask."""
    return PermissionResultDeny(message="Study mode only allows `uv run st` commands.")


def _options(llm_url: str, resume: str | None = None, append: str = "",
             hidden: frozenset[str] = frozenset(), reader: bool = False,
             settings: list[list[str]] | None = None) -> ClaudeAgentOptions:
    """llm_url: the chat's secret path on the local API pass-through (never sent to the
    browser). hidden: works this chat's `st` commands don't show. reader: someone other than
    the owner, whose chat has no Read tool, so every text comes through `st` and its hiding.
    settings: the reader's settings in words (theo.prefs.describe); the Stop hook saves them with
    each question of the conversation (st.conversation)."""
    env = {"ANTHROPIC_BASE_URL": llm_url,
           # Study mode has no use for the repo's git status, and it changes the prompt.
           "CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS": "1",
           **st_settings.for_agent(hidden, json.dumps(settings) if settings else "")}
    return ClaudeAgentOptions(
        env=env,
        cwd=STUDY_DIR,
        setting_sources=["project", "local"],
        # The reader's answer preferences (theo.prefs) are appended to the study prompt.
        system_prompt={"type": "preset", "preset": "claude_code", **({"append": append} if append else {})},
        tools=["Bash", "Skill"] if reader else ["Bash", "Read", "Skill"],
        can_use_tool=_deny,
        include_partial_messages=True,
        model=config.MODEL,
        resume=resume,
    )


def open_index(index_db: Path, hidden: frozenset[str] = frozenset()):
    """The library's index without the hidden works, or None if it isn't built."""
    try:
        return Q.connect(index_db, hidden)
    except NotReady:
        return None


def citer(db):
    """node ID -> its short citation, for the lookups' labels (None without an index)."""
    return (lambda nid: Q.cite(db, nid)) if db else None


def tool_detail(tool_input: dict) -> str:
    """What a tool call did, for the details view: the command, file or skill."""
    return (tool_input.get("command") or tool_input.get("file_path") or tool_input.get("skill")
            or str(tool_input))


def _tool_result_text(block: ToolResultBlock) -> str:
    c = block.content
    if isinstance(c, str):
        return c
    return "\n".join(x.get("text", "") for x in (c or []) if isinstance(x, dict))


class Session:
    def __init__(self, proxy: Proxy, data_dir: Path, index_db: Path, resume: str | None = None,
                 prefs: Prefs | None = None,
                 hidden: frozenset[str] = frozenset(), reader: bool = False) -> None:
        """proxy: this server's API pass-through (theo.llmproxy). data_dir, index_db: where Theo
        keeps its files and the library's index (theo.settings). resume: a Claude Code session
        ID to continue (its earlier turns are the context). hidden, reader: see _options; a reader
        also gets answers in plain language (READER)."""
        self.id = uuid.uuid4().hex
        self.proxy = proxy
        self.data_dir, self.index_db = data_dir, index_db
        # The API pass-through path; never leaves the server. Its entry says whose calls they are.
        self.key = proxy.register(chat=self.id, user_id=None, kind="answer")
        self.resumed = resume
        self.conversation: str | None = resume
        self.prefs = prefs
        self.hidden = frozenset(hidden)
        # Appended to the study prompt: who the reader is, their preferences, the hidden usage report.
        append = "\n\n".join(x for x in (READER if reader else "", alternatives_note(self.hidden),
                                          prompt_addition(prefs),
                                          usage.INSTRUCTION if usage.report_enabled() else "") if x)
        self._append, self._reader = append, reader
        self.settings = describe(prefs)       # shown under each answer, and saved with it
        self.client = ClaudeSDKClient(options=_options(proxy.url(self.key), resume, append, self.hidden, reader,
                                                       self.settings))
        self.lock = asyncio.Lock()
        self.connected = False
        self.suspended = False     # its process was shut down while idle; restart it from the transcript
        self.last_used = time.monotonic()
        self.questions: list[str] = []
        self.busy = False          # claimed by the API before a reply starts streaming
        self.interrupted = False   # Stop was pressed during the current turn
        self.dirty = False         # a turn was abandoned midway; its leftovers must be drained
        self.cost_total = 0.0      # Claude Code reports the chat's running cost; we report per turn
        self.user = None           # set by Sessions.new
        self.turn_started: float | None = None
        self.turn = None           # the latest answer (theo.routes.chat.Turn), kept for reconnecting

    async def close(self) -> None:
        self.proxy.release(self.key)
        if self.connected:
            try:
                await self.client.disconnect()
            finally:
                self.connected = False

    async def suspend(self) -> None:
        """Shut down the idle Claude Code process to free its memory. The chat goes on: the next
        question starts a new process that resumes the conversation from its transcript."""
        if not self.connected or self.lock.locked():
            return
        try:
            await self.client.disconnect()
        finally:
            self.connected = False
            self.suspended = True
            self.dirty = False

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

    async def ask(self, text: str, refresh: bool = False, kind: str = "answer"):
        """refresh: skip the response cache for this turn (fresh answers replace the cached ones).
        kind: what the turn is for, in the cost log (answer, deeper, refresh, restore)."""
        self.proxy.keys.get(self.key, {})["kind"] = kind
        async with self.lock:
            theo_log.begin(self.id, self.conversation)
            t0 = time.monotonic()
            try:
                async for ev in self._ask(text, refresh):
                    yield ev
            except Exception as e:
                log.exception("answer failed")
                self._record({"total": round(time.monotonic() - t0, 1)}, None, "none", "error",
                             f"{type(e).__name__}: {e}", None)
                raise
            finally:
                self.busy = False

    def _record(self, timing: dict, cost: float | None, cached: str, outcome: str,
                error: str | None, saved: bool | None) -> None:
        try:
            costs.record_answer(self.data_dir, self.proxy.keys.get(self.key) or {}, timing, cost, cached, outcome=outcome,
                                error=error, session=self.conversation, saved=saved)
        except Exception:                            # the record must never break an answer
            log.exception("answer record failed")

    async def _ask(self, text: str, refresh: bool):  # noqa: C901
        t0 = time.monotonic()
        wall0 = time.time()                   # to tell a conversation saved by this turn's Stop hook
        self.last_used = t0
        self.turn_started = t0                # for Right now in the owner's Usage
        self.interrupted = False
        if self.dirty:
            await self._drain()
        self.questions.append(text)
        self.proxy.stats.start_turn(self.key, bypass=refresh)
        if not self.connected:
            if self.suspended:              # resume the conversation in a new process
                self.client = ClaudeSDKClient(options=_options(self.proxy.url(self.key), self.conversation,
                                                               self._append, self.hidden, self._reader,
                                                               self.settings))
                self.suspended = False
                self.cost_total = 0.0       # the new process counts its cost from zero
            await self.client.connect()
            self.connected = True
        started = time.monotonic() - t0       # starting (or resuming) the Claude Code process
        db = open_index(self.index_db, self.hidden)
        commands: list[str] = []
        answer: list[str] = []
        calls: dict[str, str] = {}             # tool_use id -> Bash command
        tool_start: dict[str, float] = {}      # tool_use id -> when the tool was asked for
        tool_spans: list[tuple[float, float]] = []   # (start, end) of each tool call
        tool_calls = 0
        api_seconds, turns = None, None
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
                        tool_start[b.id] = time.monotonic()
                        tool_calls += 1
                        if b.name == "Bash":
                            commands.append(b.input.get("command", ""))
                            calls[b.id] = b.input.get("command", "")
                        if msg.parent_tool_use_id is None:
                            answer = []            # text before a lookup is a progress note
                            hide.reset()
                            yield {"type": "reset"}
                        yield {"type": "activity", "tool": b.name,
                               "label": activity(b.name, b.input, citer(db)),
                               "detail": tool_detail(b.input)}
                    elif isinstance(b, TextBlock) and msg.parent_tool_use_id is None:
                        if b.text.strip():
                            answer.append(b.text.strip())
            elif isinstance(msg, UserMessage) and isinstance(msg.content, list):
                for b in msg.content:
                    if isinstance(b, ToolResultBlock):
                        if b.tool_use_id in tool_start:
                            tool_spans.append((tool_start.pop(b.tool_use_id), time.monotonic()))
                        output = _tool_result_text(b)
                        if b.tool_use_id in calls:
                            outputs.append((calls[b.tool_use_id], output))
                        yield {"type": "result", "detail": output[:600]}
            elif isinstance(msg, ResultMessage):
                self.conversation = msg.session_id or self.conversation
                theo_log.set_session(self.conversation)
                if self.conversation:                 # its cached responses, deleted with it
                    with contextlib.suppress(Exception):
                        llmcache.tag(self.data_dir, self.id, self.conversation)
                api_seconds = msg.duration_api_ms / 1000 if msg.duration_api_ms is not None else None
                turns = msg.num_turns
                if msg.total_cost_usd is not None:   # a running total for the whole chat
                    cost = max(0.0, msg.total_cost_usd - self.cost_total)
                    self.cost_total = msg.total_cost_usd
                if msg.is_error:
                    error = msg.result or msg.subtype
        self.dirty = False
        self.last_used = time.monotonic()
        cached = self.proxy.stats.summary(self.key)
        tail = hide.flush()
        if tail:
            yield {"type": "text", "text": tail}
        shown_answer, report = usage.split_report("\n\n".join(answer))
        if outputs and cached != "all":            # a replay from the cache was logged the first time
            try:
                usage.record(self.data_dir, conversation=self.conversation, question=text,
                             prefs=self.prefs.model_dump() if self.prefs else None,
                             cost=None if cost is None else max(0.0, cost), answer=shown_answer,
                             report=report, calls=outputs, commands=commands)
            except Exception:                       # logging must never break an answer
                log.exception("usage log failed")
        if cached == "all":
            cost = 0.0          # Claude Code prices replayed responses as if they were new
        # Where the time went: starting the process, the model (Claude Code's time waiting on the API),
        # the tools (st commands), and the rest (Claude Code's own work, hooks, the network).
        total = time.monotonic() - t0
        timing = {"total": round(total, 1), "start": round(started, 1), "model": round(api_seconds, 1)
                  if api_seconds is not None else None, "tools": round(covered(tool_spans), 1), "turns": turns,
                  "tool_calls": tool_calls}
        if error:
            outcome = "error"
        elif self.interrupted:
            outcome = "stopped"
        elif not shown_answer.strip():
            outcome = "empty"
        else:
            outcome = "ok"
        # The Stop hook saves the conversation once the answer is written; nothing reports its
        # failures, so check the file was written by this turn.
        saved = await saved_since(self.conversation, wall0) if outcome == "ok" and self.conversation else None
        if saved is False:
            error = hook_error(wall0) or "the Stop hook wrote nothing"
            log.error("conversation not saved: %s", error)
        self._record(timing, cost, cached, outcome, error, saved)
        level = logging.INFO if outcome in ("ok", "stopped") else logging.WARNING
        log.log(level, "%s %s in %.1fs (model %ss, tools %.1fs, %d tool calls), $%s, cache %s%s",
                self.proxy.keys.get(self.key, {}).get("kind", "answer"), outcome, total, timing["model"],
                timing["tools"], tool_calls, "?" if cost is None else f"{cost:.3f}", cached,
                f": {error}" if outcome == "error" else "")
        yield {"type": "done", "cost_usd": cost, "error": error if outcome == "error" else None,
               "cached": cached, "timing": timing, "conversation": self.conversation,
               "settings": self.settings, "saved": saved, **_finish(shown_answer, commands, db, outputs)}


async def saved_since(session_id: str, since: float) -> bool:
    """Was the session's conversation file written at or after `since` (time.time())? Waits up to
    SAVE_WAIT seconds for the Stop hook to finish."""
    deadline = time.monotonic() + SAVE_WAIT
    while True:
        name = saved_sessions().get(session_id)
        if name:
            with contextlib.suppress(OSError):
                if (conversations_dir() / name).stat().st_mtime >= since - 1:
                    return True
        if time.monotonic() >= deadline:
            return False
        await asyncio.sleep(0.2)


def hook_error(since: float) -> str | None:
    """The Stop hook's latest failure, if it was logged at or after `since` (time.time())."""
    try:
        if conversation.HOOK_ERRORS.stat().st_mtime < since - 1:
            return None
        lines = conversation.HOOK_ERRORS.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    except OSError:
        return None
    return lines[-1] if lines else None


def covered(spans: list[tuple[float, float]]) -> float:
    """Seconds during which at least one span was running: tool calls made together overlap, and
    adding up their times counted the overlap twice (so Model + Tools came to more than Total)."""
    total, end = 0.0, float("-inf")
    for a, b in sorted(spans):
        if b > end:
            total += b - max(a, end)
            end = b
    return total


def _finish(answer: str, commands: list[str], db, outputs: list[tuple[str, str]] = ()) -> dict:
    """Link the Sources bullets, and list the passages read (conversation.passages_read: the
    rule the saved conversation uses too), each with its source line. outputs: (command, output)."""
    if not db:
        return {"answer": answer, "read": []}
    return link_answer(answer, commands, conversation.passages_read(commands, list(outputs)), db)


def link_answer(answer: str, commands: list[str], read: list[str], db) -> dict:
    """{"answer": with its Sources bullets linked, "read": [{id, line}]}, for an answer whose
    commands and passages read (node IDs) are known (_finish; theo.saved)."""
    lines: dict[str, str] = {}
    for nid in cited_ids(commands) + read:
        if nid in lines:
            continue
        try:
            lines[nid] = Q.source_line(db, nid)
        except NotFound:               # unknown node ID: nothing to link
            pass
    return {"answer": link_sources(answer, lines), "read": [{"id": n, "line": lines[n]} for n in read if n in lines]}


class Sessions:
    """Live chat sessions, closed after an hour idle (part of theo.state.AppState)."""

    def __init__(self, proxy: Proxy) -> None:
        """proxy: the API pass-through their agents call through."""
        self.proxy = proxy
        self.by_id: dict[str, Session] = {}

    def new(self, data_dir: Path, index_db: Path, resume: str | None = None, prefs: Prefs | None = None,
            user=None) -> Session:
        owner = user is None or user.is_owner
        s = Session(self.proxy, data_dir, index_db, resume, prefs, hidden=frozenset(licence.hidden(owner)), reader=not owner)
        s.user = user              # a theo.accounts.User; only they can use this chat
        self.proxy.keys[s.key]["user_id"] = user.id if user else None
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
            if s.lock.locked() or s.busy:
                continue
            if now - s.last_used > IDLE_SECONDS:
                del self.by_id[sid]
                await s.close()
            elif now - s.last_used > SUSPEND_SECONDS:
                await s.suspend()

    def sharing(self, conversation: str | None, but: "Session | None" = None) -> list["Session"]:
        """Other live chats on the same conversation (the same reader on another device)."""
        if not conversation:
            return []
        return [s for s in self.by_id.values() if s is not but and s.conversation == conversation]

    def snapshot(self) -> dict:
        """Right now: answers being written, and chats open (for the owner's Usage)."""
        now = time.monotonic()
        answering, open_ = [], []
        for s in self.by_id.values():
            who = s.user.name if s.user else "Local (no sign-in)"
            if s.busy or s.lock.locked():
                answering.append({"name": who, "question": s.questions[-1] if s.questions else "",
                                  "seconds": round(now - (s.turn_started or now))})
            else:
                open_.append({"name": who, "idle_seconds": round(now - s.last_used), "questions": len(s.questions),
                              "asleep": s.suspended or not s.connected})
        answering.sort(key=lambda a: -a["seconds"])
        open_.sort(key=lambda o: o["idle_seconds"])
        return {"answering": answering, "open": open_}

    def active(self) -> int:
        """How many chats are answering right now (each runs a Claude Code process and its tools)."""
        return sum(1 for s in self.by_id.values() if s.busy or s.lock.locked())

    async def close_all(self) -> None:
        for s in list(self.by_id.values()):
            await s.close()
        self.by_id.clear()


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
