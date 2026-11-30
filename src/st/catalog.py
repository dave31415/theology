"""The library catalog (catalog.yaml): one entry per work or Bible, with its display name,
citation style, licence and source files. Everything else reads per-work facts from here.

    from st import catalog
    catalog.work("hodge").display          # 'Charles Hodge, Systematic Theology (1871–73)'
    catalog.path("hodge", "vol2")          # texts/theology/systematic/Hodge_Systematic-Theology_Vol-2.pdf
    catalog.external_ok("grudem")          # False: never sent to an external service
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from st.books import ROOT

CATALOG = ROOT / "catalog.yaml"
TEXTS = ROOT / "texts"


@dataclass
class File:
    path: str                       # under texts/
    sha256: str | None = None
    url: str | None = None
    role: str | None = None         # 'vol2', 'layout', 'about', … (None = the main file)
    zip_member: str | None = None
    user_supplied: bool = False
    note: str | None = None
    was: str | None = None          # previous path, migrated by st fetch

    @property
    def abspath(self) -> Path:
        return TEXTS / self.path


@dataclass
class Entry:
    id: str
    kind: str                       # work | bible
    display: str
    title: str | None = None
    author: str | None = None
    label: str | None = None        # Bibles: short label ('KJV')
    cite: dict = field(default_factory=dict)
    year: int | None = None
    tradition: str | None = None
    category: str | None = None
    tags: list[str] = field(default_factory=list)
    pages: str = "printed"          # printed | pdf | none
    page_note: str | None = None
    note: str | None = None
    provenance: str | None = None
    licence: dict = field(default_factory=dict)
    collection: str | None = None   # manifest under sources/ listing many files
    ingest: dict = field(default_factory=dict)   # how st ingest builds it, when not in its registry:
                                                 # {importer: ccel, levels: [...], commentary: true}
    files: list[File] = field(default_factory=list)


@lru_cache(maxsize=1)
def _load() -> tuple[dict[str, Entry], dict[str, Entry], list[File]]:
    """(works, bibles, support files). Work IDs and Bible version IDs are separate namespaces:
    `wlc` is both the Westminster Larger Catechism and the Westminster Leningrad Codex."""
    d = yaml.safe_load(CATALOG.read_text())
    works, bibles_ = {}, {}
    for w in d["works"]:
        w = dict(w)
        files = [File(**f) for f in w.pop("files", [])]
        e = Entry(**w, files=files)
        ns = bibles_ if e.kind == "bible" else works
        if e.id in ns:
            raise SystemExit(f"catalog.yaml: duplicate {e.kind} id {e.id!r}")
        ns[e.id] = e
    support = [File(**f) for f in d.get("support_files", [])]
    return works, bibles_, support


def entries() -> dict[str, Entry]:
    """The works (not the Bibles), by work ID."""
    return _load()[0]


def work(wid: str) -> Entry:
    try:
        return entries()[wid]
    except KeyError:
        raise SystemExit(f"{wid!r} is not in catalog.yaml") from None


def bible(vid: str) -> Entry:
    try:
        return _load()[1][vid]
    except KeyError:
        raise SystemExit(f"Bible {vid!r} is not in catalog.yaml") from None


def _file(e: Entry, role: str | None) -> Path:
    for f in e.files:
        if f.role == role:
            return f.abspath
    raise SystemExit(f"catalog.yaml: {e.kind} {e.id} has no file with role {role!r}")


def path(wid: str, role: str | None = None) -> Path:
    """The file of a work with this role (None = its main file)."""
    return _file(work(wid), role)


def bible_path(vid: str) -> Path:
    return _file(bible(vid), None)


def all_files() -> list[File]:
    """Every single file listed in the catalog (collections excluded)."""
    works, bibles_, support = _load()
    return [f for e in [*works.values(), *bibles_.values()] for f in e.files] + support


def collections() -> list[tuple[Entry, dict]]:
    out = []
    for e in entries().values():
        if e.collection:
            out.append((e, yaml.safe_load((ROOT / e.collection).read_text())))
    return out


def external_ok(wid: str) -> bool:
    """May this work's text be sent to an external service (e.g. Jev reranking)?"""
    e = entries().get(wid)
    return bool(e and e.licence.get("send_to_external_services", False))


def bibles() -> list[Entry]:
    return list(_load()[1].values())
