"""Where releases are kept: what publishing and pulling need of a bucket, and a folder that
stands in for one (the tests, and trying the whole path out without AWS). The S3 one is st.release.s3.

A key's *version* is what a conditional write compares: S3's ETag, or here a hash of the bytes."""

from __future__ import annotations

import fcntl
import hashlib
import shutil
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from st.errors import NotFound, StError

ABSENT = ""                           # the version of a key that must not exist yet
Progress = Callable[[int], None]      # called with the bytes just sent or received


class Conflict(StError):
    """A conditional write lost: the key was written by someone else since it was read."""


@dataclass(frozen=True)
class Listed:
    key: str
    size: int
    modified: float                   # seconds since 1970


class Store(Protocol):
    def read(self, key: str) -> tuple[bytes, str]:
        """A small object and its version. NotFound if there is none."""

    def write(self, key: str, data: bytes, expect: str | None = None) -> None:
        """Write a small object. `expect` makes it conditional: ABSENT, only if the key doesn't
        exist; a version, only if the key still has it. Conflict when the condition fails."""

    def upload(self, key: str, path: Path, progress: Progress | None = None) -> None:
        """Send a file of any size."""

    def download(self, key: str, path: Path, progress: Progress | None = None) -> None:
        """Fetch an object into a file. NotFound if there is none."""

    def objects(self, prefix: str) -> Iterator[Listed]:
        """Every object whose key starts with `prefix`."""

    def delete(self, keys: list[str]) -> None:
        """Delete these objects; one that isn't there is no error."""


class FolderStore:
    """A folder as the store: each key is a file under it."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def __str__(self) -> str:
        return str(self.root)

    def _path(self, key: str) -> Path:
        if not key or key.startswith("/") or ".." in key.split("/"):
            raise ValueError(f"bad key {key!r}")
        return self.root / key

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """One writer at a time, across processes and threads: what makes write() conditional."""
        with open(self.root / ".lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def _put(self, path: Path, write: Callable[[Path], object]) -> None:
        """A whole file or none: written beside its place, then renamed into it."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}")
        write(tmp)
        tmp.replace(path)

    def read(self, key: str) -> tuple[bytes, str]:
        try:
            data = self._path(key).read_bytes()
        except FileNotFoundError as e:
            raise NotFound(f"{key} isn't in {self}") from e
        return data, hashlib.sha256(data).hexdigest()

    def _version(self, key: str) -> str:
        try:
            return self.read(key)[1]
        except NotFound:
            return ABSENT

    def write(self, key: str, data: bytes, expect: str | None = None) -> None:
        with self._locked():
            if expect is not None and self._version(key) != expect:
                raise Conflict(f"{key} was written by someone else")
            self._put(self._path(key), lambda tmp: tmp.write_bytes(data))

    def upload(self, key: str, path: Path, progress: Progress | None = None) -> None:
        self._put(self._path(key), lambda tmp: shutil.copyfile(path, tmp))
        if progress:
            progress(path.stat().st_size)

    def download(self, key: str, path: Path, progress: Progress | None = None) -> None:
        try:
            shutil.copyfile(self._path(key), path)
        except FileNotFoundError as e:
            raise NotFound(f"{key} isn't in {self}") from e
        if progress:
            progress(path.stat().st_size)

    def objects(self, prefix: str) -> Iterator[Listed]:
        for p in sorted(self.root.rglob("*")):
            key = p.relative_to(self.root).as_posix()
            if p.is_file() and not p.name.startswith(".") and key.startswith(prefix):
                st = p.stat()
                yield Listed(key, st.st_size, st.st_mtime)

    def delete(self, keys: list[str]) -> None:
        for key in keys:
            self._path(key).unlink(missing_ok=True)
