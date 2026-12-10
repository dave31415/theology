"""theo — run the Theo web app."""

from __future__ import annotations

from dataclasses import replace

import typer
import uvicorn

from st.paths import ROOT
from theo import accounts, bookqueue, costs, llmcache, usage
from theo import settings as theo_settings
from theo.api import create_app

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Theo, the study library's web app.")


@app.callback()
def main():
    """Theo, the study library's web app."""


@app.command()
def serve(port: int = typer.Option(8000, "--port", "-p"),
          host: str = typer.Option("127.0.0.1", "--host", help="0.0.0.0 to listen beyond this machine (a server)"),
          reload: bool = typer.Option(False, "--reload", help="Restart on code changes (development)"),
          no_cache: bool = typer.Option(False, "--no-cache",
                                        help="Don't use or fill the API response cache (same as THEO_CACHE=0)"),
          no_auth: bool = typer.Option(False, "--no-auth",
                                       help="No sign-in: you are the owner (this machine only)")):
    """Serve Theo on http://127.0.0.1:PORT (this machine only, unless --host)."""
    if no_auth and host not in ("127.0.0.1", "localhost"):
        raise typer.BadParameter("--no-auth only works with --host 127.0.0.1", param_hint="--no-auth")
    settings = theo_settings.load()
    # The port: the agent's API calls come back through this server.
    settings = replace(settings, port=port, cache=settings.cache and not no_cache,
                       auth=settings.auth and not no_auth)
    if settings.auth and accounts.owner() is None:
        typer.echo("No owner account yet: create one with `theo user add USERNAME --owner` "
                   "(or use --no-auth on this machine).")
    typer.echo(f"API response cache: {'on' if settings.cache else 'off'} ({llmcache.DB_PATH})")
    if not (ROOT / "web" / "dist" / "index.html").exists():
        typer.echo("Note: web/dist is not built, so only the API is served. "
                   "Run `npm run build` in web/, or `npm run dev` there for development.")
    if reload:
        # uvicorn starts the app afresh, in another process, on each change: it is given the app's
        # name, and the settings go by the environment (create_app loads them there).
        theo_settings.export(settings)
        uvicorn.run("theo.api:create_app", factory=True, host=host, port=port, reload=True,
                    reload_dirs=[str(ROOT / "src")])
    else:
        uvicorn.run(create_app(settings), host=host, port=port)


cache_app = typer.Typer(no_args_is_help=True, help="The API response cache (data/llm_cache.db).")
app.add_typer(cache_app, name="cache")


@cache_app.command("info")
def cache_info():
    """How many responses are cached, their size, and how often they were reused."""
    i = llmcache.info()
    typer.echo(f"{i['path']}\n{i['entries']:,} responses, {i['bytes'] / 1e6:.1f} MB, reused {i['hits']:,} times (counts restart when Refresh replaces a response)"
               + (f"\noldest {i['oldest']}, newest {i['newest']}" if i["entries"] else ""))
    typer.echo(f"cache is {'on' if theo_settings.load().cache else 'off (THEO_CACHE=0)'}")


@cache_app.command("clear")
def cache_clear(yes: bool = typer.Option(False, "--yes", "-y", help="Don't ask for confirmation")):
    """Delete every cached response."""
    n = llmcache.info()["entries"]
    if not n:
        typer.echo("The cache is already empty.")
        return
    if not yes:
        typer.confirm(f"Delete all {n:,} cached responses?", abort=True)
    llmcache.clear()
    typer.echo(f"Deleted {n:,} cached responses.")


@app.command("usage")
def usage_report():
    """What context the agent was sent and what it used (data/usage.db)."""
    typer.echo(usage.report_text())


user_app = typer.Typer(no_args_is_help=True, help="Accounts (data/app.db).")
app.add_typer(user_app, name="user")


def _new_password() -> str:
    return typer.prompt("Password (10+ characters)", hide_input=True, confirmation_prompt=True)


@user_app.command("add")
def user_add(username: str, name: str = typer.Option(None, "--name", help="Display name (default: the username)"),
             owner: bool = typer.Option(False, "--owner", help="The owner: every work, no quota, can invite")):
    """Create an account directly (the owner's, usually; friends join by invitation)."""
    try:
        u = accounts.create_user(username, name or username, _new_password(), "owner" if owner else "friend")
    except accounts.AccountError as e:
        raise typer.BadParameter(str(e))
    typer.echo(f"Created {u.role} {u.username}.")


@user_app.command("list")
def user_list():
    """Every account, with its role, status, questions and whether it is disabled."""
    for u in accounts.people():
        typer.echo(f"- {u['username']} ({u['name']}) · {u['role']} · {u['status']}"
                   + (" (waiting for approval)" if u["waiting"] else "")
                   + f" · {u['total']} questions · since {u['created'][:10]}"
                   + (" · disabled" if u["disabled"] else ""))


@user_app.command("approve")
def user_approve(username: str, limit: int = typer.Option(None, "--limit", help="Questions a day (default: the admin page's Questions a day)")):
    """Approve someone who signed up: from their free trial to the daily limit."""
    try:
        uid = next(u["id"] for u in accounts.people() if u["username"].lower() == username.lower())
        accounts.set_status(uid, "approved")
        if limit is not None:
            accounts.set_limit(uid, limit)
    except StopIteration:
        raise typer.BadParameter(f"No user {username!r}")
    except accounts.AccountError as e:
        raise typer.BadParameter(str(e))
    typer.echo(f"{username} approved.")


@user_app.command("password")
def user_password(username: str):
    """Set a new password for an account."""
    try:
        accounts.set_password(username, _new_password())
    except accounts.AccountError as e:
        raise typer.BadParameter(str(e))
    typer.echo("Password changed.")


@user_app.command("disable")
def user_disable(username: str, enable: bool = typer.Option(False, "--enable", help="Enable it again")):
    """Stop an account signing in (and sign it out everywhere), or --enable it again."""
    try:
        accounts.set_disabled(username, not enable)
    except accounts.AccountError as e:
        raise typer.BadParameter(str(e))
    typer.echo(f"{username} {'enabled' if enable else 'disabled'}.")


@app.command("invite")
def invite(note: str = typer.Option("", "--note", "-n", help="Who it's for, to recognise it later"),
           url: str = typer.Option(None, "--url", help="Theo's address (default: the admin page's Site address, else localhost)")):
    """Make an invitation link for a friend (valid for 14 days, usable once)."""
    token = accounts.invite("friend", note)
    base = (url or accounts.site_url() or "http://127.0.0.1:8000").rstrip("/")
    typer.echo(f"{base}/join/{token}")


@app.command("signup")
def signup(question: str = typer.Option(None, "--question", help="The question (default: the street the church is on)"),
           close: bool = typer.Option(False, "--close", help="Close sign-up (invitations still work)")):
    """Open sign-up: set the question new readers must answer, and its answer (asked for here, so
    it stays out of the shell history; kept in data/app.db, never in the repository)."""
    if close:
        accounts.set_setting("signup_answer", "")
        typer.echo("Sign-up is closed.")
        return
    if question:
        accounts.set_setting("signup_question", question)
    q, _ = accounts.signup_question()
    answer = typer.prompt(f"Answer to \"{q}\"", hide_input=True)
    accounts.set_setting("signup_answer", " ".join(answer.split()))
    typer.echo(f"Sign-up is open. New readers answer \"{q}\" and get {accounts.trial_questions()} free questions.")


@app.command("costs")
def costs_report(days: int = typer.Option(7, "--days", "-d", help="How many days back")):
    """What the API cost, by user, purpose, model and day (data/app.db; the Console has the bill)."""
    typer.echo(costs.report_text(days))


@app.command("book-queue")
def book_queue():
    """Gather the books answers recommend adding into improvements/book-queue.md, most often first
    (theo.bookqueue). Asks a small model only about sections it hasn't seen."""
    path, n, new, todo = bookqueue.run()
    typer.echo(f"{path}: {todo} works to consider, from {n} sections ({new} new).")
