"""Publishing this machine's library as a release, and pruning old ones.

A publish uploads whatever files the store doesn't have, writes the release's manifest, and only
then moves the pointer, with a conditional write: it succeeds only if the pointer still names what
this machine read at the start. Of two machines publishing at once, one wins; the other is refused
(Refused) and nothing it uploaded is live. Indexes are never merged."""

from __future__ import annotations

import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from st.errors import NotReady, StError
from st.index import vectors as V
from st.release.model import (HISTORY, POINTER, THREADS, Blob, Library, Manifest, Pointer, State, digest, new_id,
                              read_manifest, read_pointer)
from st.release.store import ABSENT, Conflict, Store
from st.release.transfer import Meter, Say, pack, quiet, size

KEEP = 5                              # releases kept: the live one and the four before it
GRACE = 2 * 86400                     # nothing younger than this is pruned: it may be a publish under way


class Refused(StError):
    """This library may not be published (or pulled over) as things stand; the message says what to do."""


@dataclass(frozen=True)
class Author:
    by: str                           # who is publishing: user@machine
    commit: str | None                # the code here
    dirty: bool                       # … with uncommitted changes


def _check_ready(lib: Library, state: State | None) -> None:
    if not lib.index_db.exists():
        raise NotReady("No index here to publish. Run: uv run st index")
    if not V.current(lib.index_db):
        raise NotReady("The vectors are out of date with the index: run `uv run st index` first.")
    if state and state.reindex and state.build_id == lib.build_id():
        raise Refused(f"Release {state.manifest.id} brought books this index doesn't have yet: "
                      "run `uv run st index`, try it out, then publish.")


def _check_fresh(state: State | None, pointer: Pointer | None, force: bool) -> None:
    """The stale-publish guard: this library must have been built on the release that is live."""
    mine = state.manifest.id if state else None
    if pointer is None or pointer.release == mine or force:
        return
    raise Refused(f"The live release is {pointer.release} (published by {pointer.by}, {pointer.at}), but this "
                  f"library was built on {mine or 'no release'}. Publishing it would drop whatever that release "
                  "added. Pull it (deploy/pull-data.sh --here), run `uv run st index` if it says to, and publish "
                  "again; --force publishes anyway.")


def _check_whole(state: State | None, manifest: Manifest, force: bool) -> None:
    """A release takes its texts and books from this machine, and whoever pulls it loses the files
    it lacks: so a machine that is missing many of them may not publish."""
    if state is None:
        return
    if not state.working_set:
        raise Refused("This machine has the index only, not the texts and books (it pulled with --index-only), "
                      "so it can't publish. deploy/pull-data.sh --here brings them.")
    base = {f"texts/{p}" for p in state.manifest.texts} | {f"data/books/{p}" for p in state.manifest.books}
    here = {f"texts/{p}" for p in manifest.texts} | {f"data/books/{p}" for p in manifest.books}
    lost = sorted(base - here)
    if len(lost) > max(20, len(base) // 10) and not force:
        raise Refused(f"{len(lost):,} of the {len(base):,} texts and books of release {state.manifest.id} are missing "
                      f"here (the first: {lost[0]}). Publishing would remove them for everyone who pulls. "
                      "deploy/pull-data.sh --here brings them back; --force publishes without them.")


def _sources(lib: Library, manifest: Manifest) -> dict[Blob, Path]:
    """Where each blob of the release is on this machine."""
    files = {manifest.index: lib.index_db}
    files |= {b: lib.vectors_dir / name for name, b in manifest.vectors.items()}
    files |= {b: lib.texts / path for path, b in manifest.texts.items()}
    files |= {b: lib.books / path for path, b in manifest.books.items()}
    return files


def upload(store: Store, lib: Library, manifest: Manifest, say: Say) -> int:
    """Send the release's files the store doesn't have yet. Returns how many."""
    have = {o.key for o in store.objects("blobs/")}
    todo = {b: p for b, p in _sources(lib, manifest).items() if b.key not in have}
    if not todo:
        return 0
    packed = lib.incoming / "theology.db.zst"
    try:
        if manifest.index in todo:
            say(f"Compressing the index ({size(manifest.index.size)}) …")
            lib.incoming.mkdir(parents=True, exist_ok=True)
            if pack(lib.index_db, packed) != manifest.index:
                raise StError("The index changed while it was being published. Publish again.")
            todo[manifest.index] = packed
        total = sum(p.stat().st_size for p in todo.values())
        say(f"Uploading {len(todo):,} files ({size(total)}) to {store} …")
        meter = Meter("uploaded", total, say)
        with ThreadPoolExecutor(THREADS) as pool:
            list(pool.map(lambda item: store.upload(item[0].key, item[1], meter), todo.items()))
            # A file edited between being hashed and being sent would sit in the store under the
            # wrong hash for good (later publishes skip a key that exists): look again, and take
            # back any that changed. The index was compared as it was compressed.
            sent = [(b, p) for b, p in todo.items() if b != manifest.index]
            changed = [(b, p) for (b, p), now in zip(sent, pool.map(lambda item: digest(item[1]), sent), strict=True)
                       if now.sha256 != b.sha256]
        if changed:
            store.delete([b.key for b, _ in changed])
            raise StError(f"{len(changed)} file(s) changed while being published (the first: {changed[0][1]}). "
                          "Nothing was made live. Publish again.")
    finally:
        shutil.rmtree(lib.incoming, ignore_errors=True)
    return len(todo)


def _go_live(store: Store, manifest: Manifest, pointer: Pointer | None, version: str) -> None:
    """Move the pointer to this release, if it is still where it was read."""
    earlier = pointer.history if pointer else ()
    new = Pointer(manifest.id, manifest.at, manifest.by, (manifest.id, *earlier)[:HISTORY])
    try:
        store.write(POINTER, new.to_json(), expect=version)
    except Conflict as e:
        live = read_pointer(store)[0]
        who = f"{live.release} (by {live.by})" if live else "another release"
        raise Refused(f"Someone else published {who} while this was uploading, so this one ({manifest.id}) "
                      "was not made live. Pull theirs (deploy/pull-data.sh --here), run `uv run st index`, "
                      "and publish again.") from e


def make_live(store: Store, release: str, by: str, at: str) -> bool:
    """Make an earlier release the live one again (after a bad publish): the pointer is moved back
    to it, by the same conditional write as a publish. False if it is live already. Every machine
    then pulls it, and one built on the release it replaces must pull before it can publish."""
    read_manifest(store, release)                 # NotFound if there is no such release
    pointer, version = read_pointer(store)
    if pointer and pointer.release == release:
        return False
    earlier = tuple(r for r in (pointer.history if pointer else ()) if r != release)
    try:
        store.write(POINTER, Pointer(release, at, by, (release, *earlier)[:HISTORY]).to_json(), expect=version)
    except Conflict as e:
        raise Refused("Someone else moved the live release just now. Look at `status` and decide again.") from e
    return True


def publish(store: Store, lib: Library, author: Author, now: datetime, force: bool = False,
            keep: int = KEEP, say: Say = quiet) -> Manifest:
    """Publish the library here as a new release and make it live. Returns its manifest (that of
    the live release, when this library is already it)."""
    state = lib.state()
    pointer, version = read_pointer(store)
    _check_ready(lib, state)
    _check_fresh(state, pointer, force)
    say("Reading the library here …")
    manifest = lib.scan(new_id(now), state.manifest.id if state else None, author.commit, author.dirty,
                        author.by, f"{now:%Y-%m-%d %H:%M} UTC")
    if state and pointer and pointer.release == state.manifest.id and manifest.same_library(state.manifest):
        say(f"Nothing new: this library is release {pointer.release}, which is live.")
        return state.manifest
    _check_whole(state, manifest, force)
    if not upload(store, lib, manifest, say):
        say("Every file is already in the store.")
    store.write(Manifest.key(manifest.id), json.dumps(manifest.to_dict()).encode(), expect=ABSENT)
    _go_live(store, manifest, pointer, version)
    State(manifest, manifest.build_id).save(lib.state_file)
    say(f"Release {manifest.id} is live.")
    removed = prune(store, keep, now.timestamp())
    if removed:
        say(f"Pruned {len(removed)} old release(s): {', '.join(removed)}")
    upload(store, lib, manifest, quiet)       # in case a prune elsewhere took a file this release shares
    return manifest


def prune(store: Store, keep: int, now: float) -> list[str]:
    """Delete releases beyond the `keep` most recent that were live, and the files no kept release
    lists. A release never made live (a refused publish) goes once it is older than GRACE. Returns
    the releases removed."""
    pointer, _ = read_pointer(store)
    if pointer is None:
        return []
    found = {o.key.split("/")[1]: o for o in store.objects("releases/") if o.key.endswith("/manifest.json")}
    kept = {r for r in pointer.history[:max(keep, 1)] if r in found}
    kept |= {r for r, o in found.items() if o.modified > now - GRACE}
    used = {b.key for r in kept for b in read_manifest(store, r).blobs()}
    gone = sorted(set(found) - kept)
    store.delete([Manifest.key(r) for r in gone])
    store.delete([o.key for o in store.objects("blobs/") if o.key not in used and o.modified <= now - GRACE])
    return gone
