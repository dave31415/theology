"""The Westminster Standards in the American text, from public-domain sources.

The base is the 1647 text (Creeds.json, which `wcf1647`, `wsc1647` and `wlc1647` give unchanged);
data/westminster-american.yaml lists what the American text changes, and where each change comes
from. Every change must be found exactly once and every proof-text marker placed, or the import stops.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from st import catalog
from st.errors import CatalogError
from st.ingest.confessional import creeds_json
from st.model import Work
from st.paths import ROOT

CHANGES = ROOT / "data" / "westminster-american.yaml"
MARKER = re.compile(r"\[(\w+)\]")


def _change(text: str, node: str, pairs: list[list[str]]) -> str:
    for find, replace in pairs:
        if text.count(find) != 1:
            raise CatalogError(f"{CHANGES.name}: {node}: {find!r} is there {text.count(find)} times, not once")
        text = text.replace(find, replace)
    return text


def _mark(text: str, node: str, proofs: dict[str, str]) -> tuple[str, dict[str, str]]:
    """The text with a marker after each of the words in `proofs`, in order, and marker → references."""
    at, notes = 0, {}
    for n, (words, refs) in enumerate(proofs.items(), 1):
        m = re.compile(rf"\b{re.escape(words)}(?!\w)[,.;:]?").search(text, at)
        if m is None:
            raise CatalogError(f"{CHANGES.name}: {node}: {words!r} isn't there, or not in that order")
        text = f"{text[:m.end()]}[{n}]{text[m.end():]}"
        at, notes[str(n)] = m.end() + len(f"[{n}]"), refs
    return text, notes


def _spell(text: str, spelling: dict[str, str]) -> str:
    for old, new in spelling.items():
        text = text.replace(old, new).replace(old.capitalize(), new.capitalize())
    return text


def american(d: dict, changes: dict, spelling: dict[str, str]) -> dict:
    """A Creeds.json document with the American text's changes. References already formatted are
    given as {"Id", "Formatted"} (creeds_json.proofs)."""
    edits, proofs = dict(changes.get("changes", {})), dict(changes.get("proofs", {}))
    sections, renumber = dict(changes.get("sections", {})), dict(changes.get("renumber", {}))
    dropped = set(changes.get("drop", []))

    def notes(found: dict) -> list[dict]:
        return [{"Id": k, "Formatted": v} for k, v in found.items()]

    if d["Metadata"]["CreedFormat"] == "Catechism":
        for q in d["Data"]:
            node = f"q{q['Number']}"
            both = f"{q['Question']}\n{q.get('AnswerWithProofs') or q['Answer']}"
            q["Question"], answer = _spell(_change(both, node, edits.pop(node, [])), spelling).split("\n", 1)
            if node in proofs:
                answer, found = _mark(answer, node, proofs.pop(node))
                q["Proofs"] = notes(found)
            q["AnswerWithProofs"] = answer
    else:
        for ch in d["Data"]:
            kept = []
            for s in ch["Sections"]:
                node = f"{ch['Chapter']}.{s['Section']}"
                if node in dropped:
                    dropped.discard(node)
                    continue
                if new := sections.pop(node, None):
                    s["ContentWithProofs"], s["Proofs"] = new["text"], notes(new["proofs"])
                s["ContentWithProofs"] = _spell(_change(s.get("ContentWithProofs") or s["Content"], node,
                                                        edits.pop(node, [])), spelling)
                s["Section"] = int(renumber.pop(node, node).split(".")[1])
                kept.append(s)
            ch["Sections"] = kept
    if left := [*edits, *proofs, *sections, *renumber, *dropped]:
        raise CatalogError(f"{CHANGES.name}: no such section or question: {', '.join(map(str, left))}")
    return d


def build(texts: Path, which: str) -> Work:
    """which: wcf, wsc or wlc."""
    changes = yaml.safe_load(CHANGES.read_text(encoding="utf-8"))
    d = json.loads(catalog.path(texts, which).read_text(encoding="utf-8"))
    e = catalog.work(which)
    return creeds_json.from_data(american(d, changes[which], changes["spelling"]), which, e.title or "", e.year or 1647,
                                 e.category or "", e.cite["abbr"], file_level="Chapter" if which == "wcf" else "Work")
