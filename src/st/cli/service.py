"""For Theo and study mode: the improvement log, the lookup service, saving a conversation."""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import typer

from st.index.database import IndexDb
from st import conversation
from st.paths import ROOT
from st.server import serve
from st.cli.app import _settings, app


LOG_KINDS = ["slow-lookup", "user-unhappy", "author-missed", "tool-gap", "repeated-procedure", "data-problem"]


@app.command("log-improvement")
def log_improvement(kind: str = typer.Option(..., "--kind", "-k", help="One of: " + ", ".join(LOG_KINDS)),
                    what: str = typer.Option(..., "--what", help="What happened"),
                    suggestion: str = typer.Option("", "--suggestion", help="What might fix it"),
                    evidence: str = typer.Option("", "--evidence", help="Conversation, node IDs, queries tried")):
    """Append an entry to improvements/log.md (study mode's only way to write there)."""
    if kind not in LOG_KINDS:
        raise SystemExit(f"--kind must be one of: {', '.join(LOG_KINDS)}")
    entry = [f"\n### {date.today().isoformat()} · {kind} · open", f"**What happened:** {what.strip()}"]
    if suggestion:
        entry.append(f"**Suggestion:** {suggestion.strip()}")
    if evidence:
        entry.append(f"**Evidence:** {evidence.strip()}")
    log = ROOT / "improvements" / "log.md"
    log.parent.mkdir(exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        f.write("\n".join(entry) + "\n")
    typer.echo(f"Logged ({kind}).")


@app.command("server")
def server(ctx: typer.Context):
    """Run the lookup service: st commands are handed to it and start warm (st.server). Theo
    starts one itself; run this for terminal study mode, or leave it out (commands still work)."""
    serve(app, _settings(ctx))


@app.command("save-conversation", hidden=True)
def save_conversation(ctx: typer.Context):
    """Stop hook: read the hook JSON on stdin and save the session as Markdown. Never fails loudly."""
    hook: dict = {}
    try:
        hook = json.load(sys.stdin)
        settings = _settings(ctx)
        conversation.save(hook["session_id"], Path(hook["transcript_path"]), IndexDb(settings.index_db), settings.hidden,
                          settings.reader_settings)
    except Exception as e:                      # a hook must never break the chat
        conversation.HOOK_ERRORS.parent.mkdir(exist_ok=True)
        with open(conversation.HOOK_ERRORS, "a") as f:
            when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"{when} session {hook.get('session_id', '?') if isinstance(hook, dict) else '?'} save-conversation: {e!r}\n")
