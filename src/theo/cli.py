"""theo — run the Theo web app."""

from __future__ import annotations

import typer

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Theo, the study library's web app.")


@app.callback()
def main():
    """Theo, the study library's web app."""


@app.command()
def serve(port: int = typer.Option(8000, "--port", "-p"),
          reload: bool = typer.Option(False, "--reload", help="Restart on code changes (development)")):
    """Serve Theo on http://127.0.0.1:PORT (this machine only)."""
    import os
    import uvicorn
    os.environ["THEO_PORT"] = str(port)    # the agent's API calls come back through this server
    from st.books import ROOT
    if not (ROOT / "web" / "dist" / "index.html").exists():
        typer.echo("Note: web/dist is not built, so only the API is served. "
                   "Run `npm run build` in web/, or `npm run dev` there for development.")
    uvicorn.run("theo.api:app", host="127.0.0.1", port=port, reload=reload,
                reload_dirs=[str(ROOT / "src")] if reload else None)
