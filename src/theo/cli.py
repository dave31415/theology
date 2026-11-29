"""theo — run the Theo web app."""

from __future__ import annotations

import typer

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Theo, the study library's web app.")


@app.callback()
def main():
    """Theo, the study library's web app."""


@app.command()
def serve(port: int = typer.Option(8000, "--port", "-p"),
          reload: bool = typer.Option(False, "--reload", help="Restart on code changes (development)"),
          no_cache: bool = typer.Option(False, "--no-cache",
                                        help="Don't use or fill the API response cache (same as THEO_CACHE=0)")):
    """Serve Theo on http://127.0.0.1:PORT (this machine only)."""
    import os
    import uvicorn
    os.environ["THEO_PORT"] = str(port)    # the agent's API calls come back through this server
    if no_cache:
        os.environ["THEO_CACHE"] = "0"
    from theo import llmcache
    typer.echo(f"API response cache: {'on' if llmcache.enabled() else 'off'} ({llmcache.DB_PATH})")
    from st.books import ROOT
    if not (ROOT / "web" / "dist" / "index.html").exists():
        typer.echo("Note: web/dist is not built, so only the API is served. "
                   "Run `npm run build` in web/, or `npm run dev` there for development.")
    uvicorn.run("theo.api:app", host="127.0.0.1", port=port, reload=reload,
                reload_dirs=[str(ROOT / "src")] if reload else None)


cache_app = typer.Typer(no_args_is_help=True, help="The API response cache (data/llm_cache.db).")
app.add_typer(cache_app, name="cache")


@cache_app.command("info")
def cache_info():
    """How many responses are cached, their size, and how often they were reused."""
    from theo import llmcache
    i = llmcache.info()
    typer.echo(f"{i['path']}\n{i['entries']:,} responses, {i['bytes'] / 1e6:.1f} MB, reused {i['hits']:,} times (counts restart when Refresh replaces a response)"
               + (f"\noldest {i['oldest']}, newest {i['newest']}" if i["entries"] else ""))
    typer.echo(f"cache is {'on' if llmcache.enabled() else 'off (THEO_CACHE=0)'}")


@cache_app.command("clear")
def cache_clear(yes: bool = typer.Option(False, "--yes", "-y", help="Don't ask for confirmation")):
    """Delete every cached response."""
    from theo import llmcache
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
    from theo import usage
    typer.echo(usage.report_text())
