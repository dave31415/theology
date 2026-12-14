"""What a release is made of, in the store and on a machine.

In the store:

    current.json                    the pointer: which release is live, and the ones before it
    releases/<id>/manifest.json     one release: every file of the library, by content hash
    blobs/<sha256>[.zst]            the files themselves, each stored once however many releases use it

On a machine, DATA/library-release.json (the State) remembers which release its library came from."""

from __future__ import annotations

import hashlib
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from st.errors import NotFound, NotReady, StError
from st.index import query as Q
from st.index import vectors as V
from st.index.database import IndexDb
from st.release.store import ABSENT, Store

FORMAT = 1
POINTER = "current.json"
HISTORY = 20                          # how many earlier releases the pointer remembers
THREADS = 8


@dataclass(frozen=True)
class Blob:
    """A file's content: its hash and size. `packed`: stored zstd-compressed (the hash and size
    are still the file's own)."""
    sha256: str
    size: int
    packed: bool = False

    @property
    def key(self) -> str:
        return f"blobs/{self.sha256}" + (".zst" if self.packed else "")


Tree = dict[str, Blob]                # files by their path under a folder, '/'-separated


def _safe(path: str) -> str:
    """A path from a manifest, refused if it could land outside its folder."""
    parts = path.split("/")
    if not path or path.startswith("/") or "\\" in path or any(p in ("", ".", "..") for p in parts):
        raise StError(f"the release names a file it shouldn't: {path!r}")
    return path


def _tree(raw: dict) -> Tree:
    return {_safe(path): Blob(sha, size) for path, (sha, size) in raw.items()}


def _raw(tree: Tree) -> dict:
    return {path: [b.sha256, b.size] for path, b in sorted(tree.items())}


@dataclass(frozen=True)
class Manifest:
    id: str
    built_on: str | None              # the release this machine's library came from, if any
    build_id: str                     # the index build (st index)
    commit: str | None                # the code it was built with
    dirty: bool                       # … with uncommitted changes
    by: str
    at: str
    index: Blob                       # theology.db
    vectors: Tree                     # the files beside it in vectors/
    texts: Tree                       # the working set: the source texts …
    books: Tree                       # … and the works as Markdown

    @staticmethod
    def key(release: str) -> str:
        return f"releases/{release}/manifest.json"

    def blobs(self) -> set[Blob]:
        return {self.index, *self.vectors.values(), *self.texts.values(), *self.books.values()}

    def same_library(self, other: Manifest) -> bool:
        return (self.index, self.vectors, self.texts, self.books) == (other.index, other.vectors, other.texts, other.books)

    def to_dict(self) -> dict:
        return {"format": FORMAT, "id": self.id, "built_on": self.built_on, "build_id": self.build_id,
                "commit": self.commit, "dirty": self.dirty, "by": self.by, "at": self.at,
                "index": [self.index.sha256, self.index.size], "vectors": _raw(self.vectors),
                "texts": _raw(self.texts), "books": _raw(self.books)}

    @classmethod
    def from_dict(cls, d: dict) -> Manifest:
        if d.get("format") != FORMAT:
            raise StError(f"release {d.get('id')} is in a format this code doesn't read (update the code)")
        sha, size = d["index"]
        return cls(id=d["id"], built_on=d["built_on"], build_id=d["build_id"], commit=d["commit"],
                   dirty=d["dirty"], by=d["by"], at=d["at"], index=Blob(sha, size, packed=True),
                   vectors=_tree(d["vectors"]), texts=_tree(d["texts"]), books=_tree(d["books"]))


def read_manifest(store: Store, release: str) -> Manifest:
    try:
        data, _ = store.read(Manifest.key(release))
    except NotFound as e:
        raise NotFound(f"There is no release {release} in {store}") from e
    return Manifest.from_dict(json.loads(data))


@dataclass(frozen=True)
class Pointer:
    release: str
    at: str
    by: str
    history: tuple[str, ...] = ()     # the releases that have been live, newest (this one) first

    def to_json(self) -> bytes:
        return json.dumps({"release": self.release, "at": self.at, "by": self.by,
                           "history": list(self.history)}, indent=1).encode()


def read_pointer(store: Store) -> tuple[Pointer | None, str]:
    """The pointer and its version, for the conditional write that replaces it: (None, ABSENT)
    when nothing has been published."""
    try:
        data, version = store.read(POINTER)
    except NotFound:
        return None, ABSENT
    d = json.loads(data)
    return Pointer(d["release"], d["at"], d["by"], tuple(d["history"])), version


@dataclass(frozen=True)
class State:
    """Which release this machine's library came from (pulled, or published from here)."""
    manifest: Manifest
    build_id: str                     # this machine's index build when that was recorded
    reindex: bool = False             # books arrived since that build: st index before publishing
    working_set: bool = True          # the texts and books here were brought to that release too

    def save(self, file: Path) -> None:
        tmp = file.with_name(file.name + ".tmp")
        tmp.write_text(json.dumps({"build_id": self.build_id, "reindex": self.reindex,
                                   "working_set": self.working_set, "manifest": self.manifest.to_dict()}))
        tmp.replace(file)

    @classmethod
    def load(cls, file: Path) -> State | None:
        if not file.exists():
            return None
        d = json.loads(file.read_text())
        return cls(Manifest.from_dict(d["manifest"]), d["build_id"], d["reindex"], d["working_set"])


def digest(path: Path, packed: bool = False) -> Blob:
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
            size += len(block)
    return Blob(h.hexdigest(), size, packed)


def hash_tree(root: Path, skip: frozenset[str] = frozenset()) -> Tree:
    """Every file under root, hashed. Hidden files and those named in `skip` are left out."""
    if not root.is_dir():
        return {}
    paths = [p for p in sorted(root.rglob("*")) if p.is_file() and p.name not in skip
             and not any(part.startswith(".") for part in p.relative_to(root).parts)]
    with ThreadPoolExecutor(THREADS) as pool:
        return dict(zip((p.relative_to(root).as_posix() for p in paths), pool.map(digest, paths), strict=True))


@dataclass(frozen=True)
class Library:
    """A machine's library: the index (the vectors sit beside it) and the working set."""
    index_db: Path
    texts: Path
    books: Path

    # The READMEs in texts/ are the project's own, kept in git: they travel with the code.
    TEXTS_SKIP = frozenset({"README.md"})

    @property
    def state_file(self) -> Path:
        return self.index_db.parent / "library-release.json"

    @property
    def incoming(self) -> Path:
        """Where a download waits, on the same disk as the library, until it is checked."""
        return self.index_db.parent / ".incoming"

    @property
    def vectors_dir(self) -> Path:
        return V.files(self.index_db)[0].parent

    def state(self) -> State | None:
        return State.load(self.state_file)

    def build_id(self) -> str:
        """The index build here, "" when there is no index."""
        try:
            return Q.build_id(IndexDb(self.index_db).connect())
        except NotReady:
            return ""

    def scan(self, release: str, built_on: str | None, commit: str | None, dirty: bool, by: str, at: str) -> Manifest:
        """The library as it is here, as the manifest of a release."""
        return Manifest(id=release, built_on=built_on, build_id=self.build_id(), commit=commit, dirty=dirty,
                        by=by, at=at, index=digest(self.index_db, packed=True),
                        vectors={p.name: digest(p) for p in V.files(self.index_db)},
                        texts=hash_tree(self.texts, self.TEXTS_SKIP), books=hash_tree(self.books))


def new_id(now: datetime) -> str:
    """Release IDs sort by time; the ending keeps two made in the same second apart."""
    return f"{now:%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"
