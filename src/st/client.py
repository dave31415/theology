"""The `st` command: hands the command to the lookup service (st.server) when it is running, so it
starts warm, and otherwise runs it here. Kept to the standard library, so that handing a command
over costs a few milliseconds rather than the second it takes to load the library's modules.

ST_DIRECT=1 always runs here; ST_SERVICE_ONLY=1 never does (an error if the service can't take
the command: for tests, and for checking the service is in use)."""

from __future__ import annotations

import json
import os
import socket
import sys

from st.paths import DATA       # only os and pathlib: cheap

# Commands that must run here: the service itself, those that change the library underneath it (a
# running service keeps its own copy loaded until the index is rebuilt), and save-conversation,
# the Stop hook, which reads the hook's JSON on stdin (the service gives a command an empty one).
LOCAL = {"server", "index", "ingest", "fetch", "save-conversation"}


def _socket_path() -> str:
    if os.environ.get("ST_SOCKET"):
        return os.environ["ST_SOCKET"]
    return str(DATA / "st.sock")


def _via_service(argv: list[str]) -> int | None:
    """Run the command in the service; None if there is no service, or it refused."""
    path = _socket_path()
    if not os.path.exists(path):
        return None
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.connect(path)
    except OSError:
        s.close()
        return None                           # not running (a stale socket file): run it here
    # Sent: from here on the command may have run, so it is never run a second time here.
    try:
        with s:
            s.sendall(json.dumps({"argv": argv, "cwd": os.getcwd(), "env": dict(os.environ)}).encode() + b"\n")
            with s.makefile("rb") as f:
                line = f.readline()
    except OSError as e:
        line = b""
        why = str(e)
    else:
        why = "no reply"
    if not line:
        sys.stderr.write(f"Error: the lookup service failed ({why}). Try the command again.\n")
        return 1
    reply = json.loads(line)
    if "refused" in reply:
        return None
    sys.stdout.write(reply["out"])
    sys.stdout.flush()
    if reply["err"]:
        sys.stderr.write(reply["err"])
        sys.stderr.flush()
    return int(reply["code"])


def main() -> None:
    argv = sys.argv[1:]
    if not os.environ.get("ST_DIRECT") and not (argv and argv[0] in LOCAL):
        code = _via_service(argv)
        if code is not None:
            sys.exit(code)
    if os.environ.get("ST_SERVICE_ONLY"):
        sys.stderr.write("Error: the lookup service isn't running (or is on another library).\n")
        sys.exit(3)
    # Here, not at the top: this loads all of the library's code, which a command handed to the
    # service never needs.
    from st.cli import app  # noqa: PLC0415
    app(prog_name="st")


if __name__ == "__main__":
    main()
