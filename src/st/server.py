"""The lookup service: `st` commands answered by a process that has everything loaded already.

Each `st` command used to start from nothing: Python, the library's modules, the search model and
the passage vectors, before doing a moment's work (about a second for `st read` on the server,
several more for `st search`). `st server` loads them once, then forks a copy of itself for each
command (st.client sends it the command line, working folder and environment). A fork shares the
loaded memory, so a command starts warm; each runs in its own process, with its own environment
(ST_HIDE: the works that reader may not see) and its own output, so commands can't affect one
another and several run at once.

Theo starts it alongside the web server (theo.api); without it, `st` runs each command itself, as
before. The socket is DATA/st.sock (ST_SOCKET to move it).

The search model runs single-threaded (st.index.vectors): a process with a thread pool can't be
forked safely, and embedding one question takes milliseconds anyway.
"""

from __future__ import annotations

import io
import json
import os
import signal
import socket
import sys
import time
import traceback
from pathlib import Path

from st import paths
from st.index import vectors as V

# What must match between the client and the service: the library they read. A command from a
# client pointed at another library (the tests' fixture, say) is refused, and it runs itself.
SAME = ("ST_DATA", "ST_TEXTS")


def socket_path() -> Path:
    return Path(os.environ.get("ST_SOCKET") or paths.DATA / "st.sock")


def _preload() -> None:
    """Everything a command would otherwise load: the modules, the search model, the vectors."""
    import st.cli  # noqa: F401, PLC0415  (here, not at the top: loading everything is this function's job)
    try:
        V._load()
        V.embed_query("warm up")
    except Exception as e:                    # no index or vectors yet: commands will say so
        print(f"st server: vectors not loaded ({e})", file=sys.stderr, flush=True)


def _vectors_stamp() -> tuple:
    """When the vectors were last written: a rebuilt index (st index, deploy/push-data.sh) is
    reloaded before the next command, so no command reads stale vectors."""
    return tuple(p.stat().st_mtime if p.exists() else 0 for p in (V.OUT, V.VECS))


def _run(conn: socket.socket) -> None:
    """In the forked child: read one command, run it, send back its output and exit status."""
    with conn.makefile("rb") as f:
        req = json.loads(f.readline())
    env = req.get("env") or {}
    if any(env.get(k) != os.environ.get(k) for k in SAME):
        conn.sendall(json.dumps({"refused": "another library"}).encode() + b"\n")
        return
    os.environ.clear()
    os.environ.update(env)
    try:
        os.chdir(req.get("cwd") or "/")
    except OSError:
        pass
    out, err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    sys.stdout, sys.stderr, sys.stdin = out, err, io.StringIO("")
    code = 0
    try:
        from st.cli import app               # already loaded by _preload: this costs nothing  # noqa: PLC0415
        app(args=req.get("argv") or [], prog_name="st", standalone_mode=True)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except BaseException as e:                # a bug: report it like a crashed command would
        traceback.print_exc()
        code = 1
        del e
    for stream in (out, err):
        stream.flush()
    reply = {"code": code, "out": out.buffer.getvalue().decode("utf-8", "replace"),
             "err": err.buffer.getvalue().decode("utf-8", "replace")}
    conn.sendall(json.dumps(reply).encode() + b"\n")


def serve(path: Path | None = None) -> None:
    path = path or socket_path()
    t = time.monotonic()
    _preload()
    stamp = _vectors_stamp()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(path))
    os.chmod(path, 0o600)                     # this user only
    srv.listen(64)
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)   # children are reaped automatically
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))   # stopped: remove the socket (finally)
    print(f"st server: ready on {path} ({time.monotonic() - t:.1f}s to load)", flush=True)
    try:
        while True:
            conn, _ = srv.accept()
            if _vectors_stamp() != stamp:     # the index was rebuilt: load the new vectors
                V._load.cache_clear()
                _preload()
                stamp = _vectors_stamp()
            if os.fork() == 0:                # the child answers this command and exits
                srv.close()
                # A command's own subprocesses must report their exit status as usual.
                signal.signal(signal.SIGCHLD, signal.SIG_DFL)
                signal.signal(signal.SIGTERM, signal.SIG_DFL)
                try:
                    _run(conn)
                except BaseException:
                    pass
                finally:
                    os._exit(0)
            conn.close()
    finally:
        srv.close()
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    serve()
