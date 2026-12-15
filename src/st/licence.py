"""Licences: where each work's text may be sent.

This reads only the `licence` block of a work's catalog entry and knows nothing about what the
works are about. A licence lists the destinations its text may go to (`send_to`):

  answering_model   the model that writes answers (Claude, in study mode and Theo)
  judges            other external models that score passages (Jev: `st search --rerank`, `st topic`)

A destination that isn't listed is refused, and so is a work with no licence. A copyrighted work
the owner supplied would go to the answering model only (the library holds none now).

Who may *see* a work: everyone, unless its licence says `serve_to_others: false` (the owner's
own copies of copyrighted works). A work with `alternative_to: <work>` (a public-domain text of
the same document) is shown only to those who may not see that work. hidden() gives the works to
hide from someone; `st` hides them wherever it reads the index (st.index.database.IndexDb.connect).
A work in the index that the catalog doesn't know (unknown()) is hidden from everyone.
Comparing texts (the confession harmony) needs both: comparable() gives back the alternatives a
reader may see.
"""

from __future__ import annotations

from collections.abc import Iterable

from st import catalog

DESTINATIONS = ("answering_model", "judges")


def may_send(work_id: str, destination: str) -> bool:
    """May this work's text be sent to `destination` (one of DESTINATIONS)?"""
    if destination not in DESTINATIONS:
        raise ValueError(f"Unknown destination {destination!r}; expected one of {DESTINATIONS}")
    e = catalog.entries().get(work_id)
    return e is not None and destination in (e.licence.get("send_to") or [])


def problems(entry: catalog.Entry) -> list[str]:
    """What is wrong with an entry's licence block (for `st catalog --check`)."""
    lic = entry.licence
    out = []
    if "status" not in lic:
        out.append("no licence status")
    send_to = lic.get("send_to")
    if not isinstance(send_to, list):
        out.append("no licence send_to list")
    else:
        out += [f"unknown send_to destination {d!r}" for d in send_to if d not in DESTINATIONS]
    if lic.get("status") == "copyrighted" and "serve_to_others" not in lic and entry.kind == "work":
        out.append("copyrighted, so licence serve_to_others must be stated")
    if entry.alternative_to and entry.alternative_to not in catalog.entries():
        out.append(f"alternative_to names an unknown work {entry.alternative_to!r}")
    return out


def may_serve(work_id: str) -> bool:
    """May people other than the owner see this work?"""
    e = catalog.entries().get(work_id)
    return e is not None and e.licence.get("serve_to_others", True) is not False


def unknown(work_ids: Iterable[str]) -> set[str]:
    """The works the catalog has no entry for. Nothing says who may see them (a copyrighted work
    taken out of the catalog, but not yet out of the index), so they are hidden from everyone, the
    owner included: st.index.database hides them on every connection."""
    return set(work_ids) - catalog.entries().keys()


def hidden(owner: bool) -> set[str]:
    """The works to hide from the owner (alternatives to works they can see) or from anyone else
    (works not served to others)."""
    out = set()
    for wid, e in catalog.entries().items():
        visible = (lambda w: True) if owner else may_serve
        if not visible(wid) or (e.alternative_to and visible(e.alternative_to)):
            out.add(wid)
    return out


def comparable(hidden: Iterable[str]) -> frozenset[str]:
    """`hidden` without the alternatives anyone may see: hidden only so that a reader doesn't meet
    the same document twice, which a comparison of the two needs."""
    entries = catalog.entries()
    return frozenset(w for w in hidden if not (w in entries and entries[w].alternative_to and may_serve(w)))
