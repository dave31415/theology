"""The commands: uv run python -m st.release status | publish | pull (see the package)."""

from __future__ import annotations

import getpass
import socket
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import typer
from botocore.exceptions import BotoCoreError, ClientError
from typer.core import TyperGroup

from st.errors import NotReady, StError
from st.release.model import Library, Manifest, read_manifest, read_pointer
from st.release.publish import KEEP, Author, make_live, publish
from st.release.pull import Pulled, pull
from st.release.s3 import S3Store
from st.release.store import FolderStore, Store
from st.settings import ROOT, Settings, load


class _Group(TyperGroup):
    """Problems a person can act on are printed as "Error: …" with exit status 1, not a traceback."""

    def invoke(self, ctx):
        try:
            return super().invoke(ctx)
        except (StError, BotoCoreError, ClientError) as e:
            typer.echo(f"Error: {e}", err=True)
            raise typer.Exit(1) from e


app = typer.Typer(cls=_Group, add_completion=False, no_args_is_help=True,
                  help="Publish the library built here as a release, or pull one.")


def open_store(url: str) -> Store:
    if not url:
        raise NotReady("Nowhere to publish to or pull from: set ST_LIBRARY_STORE=s3://BUCKET (deploy/README.md).")
    if url.startswith("s3://"):
        bucket, _, prefix = url[5:].partition("/")
        return S3Store(bucket, prefix)
    return FolderStore(Path(url).expanduser())


def _library(s: Settings) -> Library:
    return Library(s.index_db, s.texts, s.books_dir)


def _git(*args: str) -> subprocess.CompletedProcess | None:
    """A git command on the project's checkout; None where there is no git (the server's image)."""
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=False)
    except OSError:
        return None


def _author() -> Author:
    head, changes = _git("rev-parse", "HEAD"), _git("status", "--porcelain", "--untracked-files=no")
    commit = head.stdout.strip() if head and head.returncode == 0 else None
    return Author(f"{getpass.getuser()}@{socket.gethostname()}", commit, bool(changes and changes.stdout.strip()))


def _code_is_behind(manifest: Manifest) -> bool:
    """The release was built with code this checkout doesn't have (so its catalog may list books
    this one doesn't know)."""
    if not manifest.commit:
        return False
    head = _git("rev-parse", "HEAD")
    if head is None or head.returncode != 0:      # no checkout here to compare with
        return False
    known = _git("merge-base", "--is-ancestor", manifest.commit, "HEAD")
    return known is None or known.returncode != 0


def _describe(m: Manifest) -> str:
    code = f"; code {m.commit[:7]}{' + uncommitted changes' if m.dirty else ''}" if m.commit else ""
    return f"{m.id} (published by {m.by}, {m.at}{code})"


@app.command()
def status(ctx: typer.Context):
    """Which release is live, the ones before it, and where this machine's library stands."""
    s: Settings = ctx.obj
    store, lib = open_store(s.library_store), _library(s)
    pointer, _ = read_pointer(store)
    typer.echo(f"Store: {store}")
    if pointer is None:
        typer.echo("Live release: none yet")
    else:
        typer.echo(f"Live release: {_describe(read_manifest(store, pointer.release))}")
        if pointer.history[1:]:
            typer.echo("Earlier: " + ", ".join(pointer.history[1:]))
    state, build = lib.state(), lib.build_id()
    if not build:
        typer.echo("This machine: no library")
    elif state is None:
        typer.echo("This machine: a library built here, from no release")
    else:
        changed = state.reindex or state.build_id != build
        note = ("; books arrived since the index was built (run st index)" if state.reindex and state.build_id == build
                else "; rebuilt here since, not published" if changed else "")
        typer.echo(f"This machine: built on {state.manifest.id}{note}")


@app.command("publish")
def publish_cmd(ctx: typer.Context,
                force: bool = typer.Option(False, "--force", help="Publish even if the live release isn't the one "
                                           "this library was built on (what it added is dropped)"),
                keep: int = typer.Option(KEEP, "--keep", help="Releases to keep; older ones are pruned")):
    """Publish the library here as a new release and make it the live one."""
    s: Settings = ctx.obj
    publish(open_store(s.library_store), _library(s), _author(), datetime.now(UTC), force, keep, typer.echo)


@app.command("live")
def live_cmd(ctx: typer.Context, release: str = typer.Argument(..., help="An earlier release (status lists them)")):
    """Make an earlier release the live one again, for every machine: after a bad publish."""
    s: Settings = ctx.obj
    store = open_store(s.library_store)
    if make_live(store, release, _author().by, f"{datetime.now(UTC):%Y-%m-%d %H:%M} UTC"):
        typer.echo(f"Release {release} is live again. The server takes it with deploy/pull-data.sh; a machine "
                   "built on the release it replaced pulls (deploy/pull-data.sh --here) before publishing.")
    else:
        typer.echo(f"Release {release} is already the live one.")


def _report(r: Pulled) -> None:
    index = {"fetched": "The index and vectors here are now that release's.",
             "same": "The index and vectors here were already that release's.",
             "kept": "The index here was built on this machine and isn't published, so it was left alone "
                     "(--replace overwrites it)."}[r.index]
    typer.echo(f"Release {r.release}. {index}")
    if r.was:
        typer.echo(f"Before this it had release {r.was} (pull --to {r.was} goes back to it).")
    if r.fetched or r.removed:
        typer.echo(f"Texts and books: {r.fetched:,} files taken from the release, {r.removed:,} removed.")
    if r.conflicts:
        typer.echo(f"{len(r.conflicts)} file(s) differ here and in the release; yours were kept (delete one and "
                   "pull again to take the release's):")
        for path in r.conflicts[:20]:
            typer.echo(f"  {path}")
    if r.reindex:
        typer.echo("Next: run `uv run st index` so the index here has the release's books too, then publish.")


@app.command("pull")
def pull_cmd(ctx: typer.Context,
             to: str = typer.Option(None, "--to", help="A named release (default: the live one)"),
             replace: bool = typer.Option(False, "--replace", help="Overwrite an index built here and not published"),
             index_only: bool = typer.Option(False, "--index-only", help="Only the index and vectors, not the "
                                             "texts and books (all that Theo reads: the server)")):
    """Bring this machine's library to the live release, or a named one."""
    s: Settings = ctx.obj
    store = open_store(s.library_store)
    result = pull(store, _library(s), to, replace, not index_only, typer.echo)
    _report(result)
    if _code_is_behind(read_manifest(store, result.release)):
        typer.echo("Note: that release was built with code this checkout doesn't have. `git pull` first, or the "
                   "catalog here may not know all its books.")


if __name__ == "__main__":
    app(obj=load())
