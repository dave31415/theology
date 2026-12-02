"""Terse answers: a short summary of a regular answer, made by a small model.

The research (searching and reading) is what an answer costs; writing it is cheap. So the agent
always writes the regular answer, and the terse one is derived from it here: one call, no tools,
no new claims. Every bracketed citation in the summary must appear in the original; any that
don't are reported so the UI can say so.
"""

from __future__ import annotations

import os
import re
import secrets
import tempfile

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, TextBlock, query

from theo import config, llmproxy, reader


MODEL = config.SUMMARY_MODEL
CITATION = re.compile(r"\[[^\[\]]{2,120}\]")

PROMPT = """You shorten answers from a theology study tool. You are given one answer. Rewrite it
as a single paragraph of at most about 80 words.

Rules:
- Use only what the answer says. Add no claims, sources, examples or opinions of your own.
- Keep the most important points: the definition or main claim, and where the main authors or
  confessions differ, if the answer says they do.
- Keep citations exactly as written, in square brackets, e.g. [WSC Q. 33] or [Hodge, ST 3:118].
  Don't invent or reformat any. Keep at most three.
- Keep short quotations word for word, or leave them out.
- Output only the paragraph: no heading, no preamble, no Sources list."""


def _options(key: str, audience: str = "") -> ClaudeAgentOptions:
    port = os.environ.get("THEO_PORT", "8000")
    note = reader.summary_note(audience)          # e.g. a child's summary stays in a child's words
    return ClaudeAgentOptions(
        model=MODEL,
        system_prompt=PROMPT + (f"\n- {note}" if note else ""),
        tools=[],
        setting_sources=[],                    # no CLAUDE.md, settings or skills
        max_turns=1,
        cwd=tempfile.gettempdir(),             # outside the repo, so no project files are picked up
        env={"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}/llm/{key}",   # through the cache
             "CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS": "1",
             # one call: no session title (a second call with the whole prompt) and no prompt
             # caching (a one-off request; caching would only add the write's premium)
             "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_PROMPT_CACHING": "1"},
    )


def unverified(summary: str, original: str) -> list[str]:
    """Citations in the summary that the original doesn't contain."""
    norm = lambda s: re.sub(r"\s+", " ", s).strip()
    have = {norm(c) for c in CITATION.findall(original)}
    return [c for c in CITATION.findall(summary) if norm(c) not in have]


async def summarize(text: str, user_id: int | None = None, audience: str = "") -> dict:
    """{"text": the summary, "unverified": citations not found in the original}."""
    parts: list[str] = []
    # a pass-through path for this call alone, so its cost is logged against the reader
    key = llmproxy.register(secrets.token_hex(16), user_id=user_id, chat=None, kind="summary")
    try:
        async for msg in query(prompt=text, options=_options(key, audience)):
            if isinstance(msg, AssistantMessage):
                parts += [b.text for b in msg.content if isinstance(b, TextBlock)]
    finally:
        llmproxy.keys.pop(key, None)
    summary = "\n".join(p.strip() for p in parts if p.strip())
    return {"text": summary, "unverified": unverified(summary, text)}
