"""Pulling a release onto this machine: the live one, or a named one (a rollback).

The index and vectors are downloaded beside the live copy, checked against the release's hashes,
and only then renamed into place: a failed or corrupt download changes nothing here. A library
that was built on this machine and not published is never overwritten unless asked (replace).

The working set (texts/ and data/books/) is merged file by file, three ways: against what this
machine last pulled or published (the base). A file only the release changed is taken; one only
changed here is kept; one changed in both is kept and reported."""

from __future__ import annotations

import shutil
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from st.errors import NotFound, StError
from st.release.model import THREADS, Blob, Library, Manifest, State, Tree, digest, hash_tree, read_manifest, read_pointer
from st.release.publish import Refused
from st.release.store import Store
from st.release.transfer import Meter, Say, fetch, quiet, size, stored_size


@dataclass
class Pulled:
    release: str
    index: str = "kept"               # 'fetched', 'same' (already this release's), or 'kept' (built here)
    fetched: int = 0                  # working-set files taken from the release
    removed: int = 0                  # … and removed because the release removed them
    conflicts: list[str] = field(default_factory=list)    # changed here and in the release: kept as here
    reindex: bool = False             # the books here are ahead of the index here: st index
    was: str | None = None            # the release the index here came from before, when it was replaced


@dataclass
class Plan:
    fetch: dict[str, Blob] = field(default_factory=dict)
    remove: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)


def plan_merge(base: Tree, theirs: Tree, mine: Tree) -> Plan:
    """What to do to `mine` to bring in what `theirs` changed since `base`."""
    plan = Plan()
    for path in sorted({*base, *theirs, *mine}):
        b, t, m = base.get(path), theirs.get(path), mine.get(path)
        if t == m or t == b:              # nothing to bring in: the same, or only changed here
            continue
        if m != b:                        # changed here too, differently
            plan.conflicts.append(path)
        elif t is None:
            plan.remove.append(path)
        else:
            plan.fetch[path] = t
    return plan


def _wanted(store: Store, to: str | None) -> Manifest:
    if to:
        return read_manifest(store, to)
    pointer, _ = read_pointer(store)
    if pointer is None:
        raise NotFound(f"Nothing has been published to {store} yet.")
    return read_manifest(store, pointer.release)


def _room(lib: Library, need: int) -> None:
    lib.index_db.parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(lib.index_db.parent).free
    if free < need:
        raise StError(f"Not enough room in {lib.index_db.parent}: the new library needs {size(need)} beside the "
                      f"live one while it is checked, and {size(free)} is free.")


def fetch_index(store: Store, lib: Library, manifest: Manifest, say: Say) -> str:
    """Bring the index and vectors here to the release's. 'same' if they already are."""
    want = {lib.index_db: manifest.index} | {lib.vectors_dir / n: b for n, b in manifest.vectors.items()}
    todo = {p: b for p, b in want.items() if not (p.exists() and digest(p).sha256 == b.sha256)}
    if not todo:
        return "same"
    stored = {b: stored_size(store, b) for b in todo.values()}
    _room(lib, sum(b.size for b in todo.values()) + sum(n for b, n in stored.items() if b.packed))
    shutil.rmtree(lib.incoming, ignore_errors=True)
    say(f"Downloading the library of release {manifest.id} ({size(sum(stored.values()))}) …")
    meter = Meter("downloaded", sum(stored.values()), say)
    try:
        arrived = {p: lib.incoming / p.name for p in todo}
        for p, b in todo.items():
            fetch(store, b, arrived[p], meter)
        say("Checked against the release's checksums; putting it in place …")
        lib.vectors_dir.mkdir(parents=True, exist_ok=True)
        for p in sorted(todo, key=lambda p: p == lib.index_db):      # the index last
            arrived[p].replace(p)
    finally:
        shutil.rmtree(lib.incoming, ignore_errors=True)
    return "fetched"


def _merge_tree(store: Store, root: Path, base: Tree, theirs: Tree, skip: frozenset[str], result: Pulled, say: Say) -> None:
    plan = plan_merge(base, theirs, hash_tree(root, skip))
    if plan.fetch:
        total = sum(b.size for b in plan.fetch.values())
        say(f"Downloading {len(plan.fetch):,} files into {root} ({size(total)}) …")
        meter = Meter("downloaded", total, say)
        with ThreadPoolExecutor(THREADS) as pool:
            list(pool.map(lambda item: fetch(store, item[1], root / item[0], meter), plan.fetch.items()))
    for path in plan.remove:
        (root / path).unlink(missing_ok=True)
    result.fetched += len(plan.fetch)
    result.removed += len(plan.remove)
    result.conflicts += [f"{root.name}/{path}" for path in plan.conflicts]


def merge_working_set(store: Store, lib: Library, base: Manifest | None, theirs: Manifest, result: Pulled, say: Say) -> None:
    say("Comparing the texts and books here with the release's …")
    _merge_tree(store, lib.texts, base.texts if base else {}, theirs.texts, lib.TEXTS_SKIP, result, say)
    _merge_tree(store, lib.books, base.books if base else {}, theirs.books, frozenset(), result, say)


def pull(store: Store, lib: Library, to: str | None = None, replace: bool = False, working_set: bool = True,
         say: Say = quiet) -> Pulled:
    """Bring this machine to a release: the live one, or `to`. `replace` lets it overwrite an
    index built here and not published. Without `working_set`, only the index and vectors (all
    that Theo reads)."""
    manifest = _wanted(store, to)
    state = lib.state()
    build = lib.build_id()
    built_here = build != "" and (state is None or state.build_id != build or state.reindex)
    if built_here and not replace and not working_set:
        raise Refused("The library here was built on this machine and isn't published; pulling would overwrite it. "
                      "--replace does that.")
    result = Pulled(manifest.id)
    if not built_here or replace:
        result.index = fetch_index(store, lib, manifest, say)
        if result.index == "fetched" and state and not built_here and state.manifest.id != manifest.id:
            result.was = state.manifest.id
    if working_set:
        base = state.manifest if state and state.working_set else None
        merge_working_set(store, lib, base, manifest, result, say)
    if result.index == "kept":
        moved = state is None or state.manifest.id != manifest.id
        result.reindex = moved or bool(state and state.reindex)
    has_working_set = working_set or bool(state and state.working_set and state.manifest.id == manifest.id)
    State(manifest, lib.build_id(), result.reindex, has_working_set).save(lib.state_file)
    return result
