"""Licences: where each work's text may be sent.

This reads only the `licence` block of a work's catalog entry and knows nothing about what the
works are about. A licence lists the destinations its text may go to (`send_to`):

  answering_model   the model that writes answers (Claude, in study mode and Theo)
  judges            other external models that score passages (Jev: `st search --rerank`, `st topic`)

A destination that isn't listed is refused, and so is a work with no licence. Copyrighted works
the owner supplied (Grudem, the 2024 Bavinck rendering) go to the answering model only.

Not enforced yet for the answering model: study mode can read any work, and the typed tools of
Phase C will check it. Who may *see* a work (the owner only, or everyone; `serve_to_others` in
Phase C) belongs here too, when there are users.
"""

from __future__ import annotations

from st import catalog

DESTINATIONS = ("answering_model", "judges")


def may_send(work_id: str, destination: str) -> bool:
    """May this work's text be sent to `destination` (one of DESTINATIONS)?"""
    if destination not in DESTINATIONS:
        raise ValueError(f"Unknown destination {destination!r}; expected one of {DESTINATIONS}")
    e = catalog.entries().get(work_id)
    return bool(e) and destination in (e.licence.get("send_to") or [])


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
    return out
