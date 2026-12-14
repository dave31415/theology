"""Moving the files: progress, the compression of the index, and checked downloads."""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable
from pathlib import Path

import zstandard

from st.errors import StError
from st.release.model import Blob, digest
from st.release.store import Store

Say = Callable[[str], object]
BLOCK = 1 << 20


def size(n: int) -> str:
    """A number of bytes, for a person: 546 MB, 2.3 GB."""
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{n / 1e6:.0f} MB" if n >= 1e6 else f"{max(n // 1000, 1)} KB"


class Corrupt(StError):
    """A downloaded file isn't the one the release lists."""


def quiet(_: str) -> None:
    """A Say that says nothing."""


class Meter:
    """Progress of a transfer, said at every tenth of the way. Safe to call from several threads."""

    def __init__(self, what: str, total: int, say: Say):
        self.what, self.total, self.say = what, max(total, 1), say
        self.done, self.shown = 0, 0
        self.lock = threading.Lock()

    def __call__(self, n: int) -> None:
        with self.lock:
            self.done += n
            tenth = min(self.done * 10 // self.total, 10)
            if tenth > self.shown:
                self.shown = tenth
                self.say(f"  {self.what} {tenth * 10}% of {size(self.total)}")


def pack(source: Path, packed: Path) -> Blob:
    """Compress a file with zstd. Returns what was read, so the caller can tell if the file
    changed since it was hashed."""
    h = hashlib.sha256()
    n = 0
    with open(source, "rb") as src, open(packed, "wb") as dst:
        with zstandard.ZstdCompressor(level=3, threads=-1).stream_writer(dst) as out:
            while block := src.read(BLOCK):
                h.update(block)
                n += len(block)
                out.write(block)
    return Blob(h.hexdigest(), n, packed=True)


def unpack(packed: Path, dest: Path) -> Blob:
    """Decompress into dest. Returns what was written."""
    h = hashlib.sha256()
    n = 0
    with open(packed, "rb") as src, open(dest, "wb") as dst:
        with zstandard.ZstdDecompressor().stream_reader(src) as stream:
            while block := stream.read(BLOCK):
                h.update(block)
                n += len(block)
                dst.write(block)
    return Blob(h.hexdigest(), n, packed=True)


def fetch(store: Store, blob: Blob, dest: Path, meter: Meter | None = None) -> None:
    """Download a blob to dest, unpacked and checked against its hash and size. dest is written
    only when it is right; Corrupt otherwise."""
    part = dest.with_name(f".{dest.name}.part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        store.download(blob.key, part, meter)
        if blob.packed:
            whole = dest.with_name(f".{dest.name}.whole")
            try:
                got = unpack(part, whole)
            except zstandard.ZstdError as e:
                whole.unlink(missing_ok=True)
                raise Corrupt(f"{dest.name} didn't arrive whole ({e})") from e
            whole.replace(part)
        else:
            got = digest(part)
        if (got.sha256, got.size) != (blob.sha256, blob.size):
            raise Corrupt(f"{dest.name} doesn't match its checksum (expected {blob.sha256[:12]}…, {blob.size:,} bytes; "
                          f"got {got.sha256[:12]}…, {got.size:,} bytes)")
        part.replace(dest)
    finally:
        part.unlink(missing_ok=True)


def stored_size(store: Store, blob: Blob) -> int:
    """How many bytes a blob takes in the store (less than its own size when packed)."""
    for o in store.objects(blob.key):
        if o.key == blob.key:
            return o.size
    raise StError(f"The release is incomplete: {blob.key} is missing from {store}")
