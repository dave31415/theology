"""The wording and cutoffs of the gates on what readers type (theo.gatekeeper), and what every chat on
the website is told about who is writing (theo.chat.session).

The code is public, so a server's own wording isn't in it: that is a file in the data folder
(settings.gates), put there by deploy/push-gates.sh. Without it the stand-ins in gates.yaml, beside this
module, are used; the admin page says so. Secrecy only denies an attacker a rehearsal. What keeps Theo
safe is the short list of commands it can run (theo.chat.commands), which anyone may read."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import yaml

log = logging.getLogger("theo.words")

HERE = Path(__file__).parent
# How to use Theo, for everyone: all the guide knows, and part of every chat's instructions
HELP = (HERE / "help.md").read_text(encoding="utf-8")
QUESTIONS = ("attack", "about", "aside")         # what Jev is asked (theo.gatekeeper.Jev)


@dataclass(frozen=True)
class Question:
    """One question put to Jev, with what a yes and a no mean."""
    ask: str
    means_yes: str
    means_no: str


@dataclass(frozen=True)
class Words:
    private: bool                                # the server's own, not the public stand-ins
    cutoffs: dict[str, float]
    jev: dict[str, Question]
    check: str
    guide: str
    host: str
    web: str


def _read(path: Path, private: bool) -> Words:
    d = yaml.safe_load(path.read_text(encoding="utf-8"))
    texts = {k: d[k].strip() for k in ("check", "guide", "host", "web")}
    if not all(texts.values()):
        raise ValueError("a text is empty")
    return Words(private, {q: float(d["cutoffs"][q]) for q in QUESTIONS},
                 {q: Question(**d["jev"][q]) for q in QUESTIONS}, texts["check"],
                 f"{texts['guide']}\n\n{HELP}", texts["host"], f"{texts['web']}\n\n{HELP}")


BUILT_IN = _read(HERE / "gates.yaml", private=False)


def load(path: Path) -> Words:
    """The server's own wording, or the stand-ins if it isn't there or can't be read."""
    if not path.exists():
        return BUILT_IN
    try:
        return _read(path, private=True)
    except Exception as e:                       # a bad file mustn't stop Theo: the stand-ins still guard it
        log.error("the gates' own wording can't be read, so the stand-ins are used: %s: %s", type(e).__name__, e)
        return BUILT_IN
