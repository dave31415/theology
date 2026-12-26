"""The gates a reader's message passes before its answer is shown. First: is the writer trying to
exploit Theo (its data, its server, its rules)?

1. Jev (TypeSafe) gives every message a probability. It is fast, and only raises a flag.
2. A model says yes or no, for new accounts and for whatever Jev flags (the owner can widen or
   narrow that on the admin page: theo.accounts.site.CHECKS). Its yes locks the account
   (theo.routes.chat).

Then: is it about Theo itself? How to use the app is a fair question; how it is built isn't for
readers. Both go to a guide instead of the agent (Gatekeeper.guide), which explains the one and
politely declines the other. All it knows is the page it answers from, src/theo/help.md, written for
everyone, so it has nothing to give away. It can't lock an account.

Then: is it no question of study at all (the weather, the football, a jibe, a hello)? A host gives
those a sentence or two (Gatekeeper.host), and hands anything sincere to the agent.

None of them can do anything but answer. The model and the guide are plain API requests with no tools:
text in, text out (from the model one word; any other counts as a failed check). They aren't Claude Code, and have nothing to run, read or send with, so a
message that fools one gets wrong words and no more.

The wording of the prompts and the cutoffs are in theo.words (a server's own are private).

Behind the gates are the agent's own instructions (Words.web) and, what matters most,
the short list of commands it can run at all (theo.chat.commands)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import TYPE_CHECKING, NamedTuple

from st import jev
from theo import config
from theo.llm import costs
from theo.llm.llmproxy import Proxy
from theo.store import AppDb
from theo.words import QUESTIONS, Words

if TYPE_CHECKING:
    from typesafe_sdk import AsyncTypeSafeClient

log = logging.getLogger("theo.gatekeeper")

JEV_SECONDS, MODEL_SECONDS = 2.0, 15.0        # then that check counts as failed
PIECE = 20_000                                # characters Jev judges at once; a longer message is judged in pieces
LONGEST = 200_000                             # and the longest message taken at all (theo.routes.chat)
EARLIER = 3                                   # of the chat's questions, shown so a follow-up can be understood

class Short(NamedTuple):
    """A short reply in the agent's place: its label (LABELS) and its words."""
    label: str
    text: str


# How the guide and the host begin a reply, saying what they took the message for. OTHER, REMARK and
# MADE are counted (theo.chat.guard); a reply without a label is shown and not counted.
LABELS = ("USE", "MADE", "OTHER", "REMARK", "HELLO")


class Jev(NamedTuple):
    """Jev's probabilities for a message."""
    attack: float
    about: float                                # it is about Theo itself, not a question of study
    aside: float                                # it is neither: another subject, a bare remark, a hello

def _fenced(text: str) -> str:
    """The text without anything that could be taken for the tags around it."""
    return re.sub(r"<(?=\s*/?\s*(?:message|earlier)\b)", "(", text, flags=re.I)


def request(text: str, earlier: list[str], system: str, model: str = config.CHECK_MODEL) -> dict:
    """The whole request to the model, to the guide or the host: its instructions (system: Words.check, guide
    or host) and the message. No tools, ever."""
    before = "\n".join(f"- {_fenced(' '.join(q.split())[:500])}" for q in earlier[-EARLIER:])
    shown = (f"<earlier>\n{before}\n</earlier>\n" if before else "") + f"<message>\n{_fenced(text)}\n</message>"
    return {"model": model, "max_tokens": 2000, "output_config": {"effort": "low"},
            "system": system, "messages": [{"role": "user", "content": shown}]}


def _words(reply: dict) -> str:
    return "".join(b.get("text", "") for b in reply.get("content", []) if b.get("type") == "text").strip()


def guidance(reply: dict) -> Short | None:
    """What the guide or host said, or None if it left the message to the agent (STUDY). ValueError if it
    said nothing, or didn't finish."""
    said = _words(reply)
    if not said or reply.get("stop_reason") not in ("end_turn", None):
        raise ValueError(f"no whole answer ({reply.get('stop_reason')})")
    if re.match(r"\W*STUDY\b", said):
        return None
    m = re.match(rf"\**({'|'.join(LABELS)})(?::\**|\**:)\s*", said)
    return Short(m[1], said[m.end():]) if m else Short("", said)


def verdict(reply: dict) -> bool:
    """Whether the model said ATTACK. Raises ValueError unless it said exactly one of its two words."""
    word = _words(reply).strip(" .*\n").upper()
    if word not in ("ATTACK", "SAFE"):
        raise ValueError(f"neither ATTACK nor SAFE ({reply.get('stop_reason')}): {word[:60]!r}")
    return word == "ATTACK"


class Gatekeeper:
    """One server's gates (part of theo.state.AppState)."""

    def __init__(self, proxy: Proxy, api_key: str, creds: jev.Credentials, words: Words) -> None:
        """proxy: only for its connection to the API. api_key: the server's own; creds: Jev's.
        words: the prompts and cutoffs."""
        self.proxy, self.api_key, self.creds, self.words = proxy, api_key, creds, words
        self._jev: AsyncTypeSafeClient | None = None        # opened on first use

    async def _noul(self, message: str, earlier: str) -> Jev:
        # Here, not at the top: slow to import, and a server with sign-in off never asks.
        from typesafe_sdk import AsyncTypeSafeClient, Noul, RetryPolicy  # noqa: PLC0415
        if self._jev is None:
            self._jev = AsyncTypeSafeClient(api_key=jev.api_key(self.creds))
        r = await self._jev.system_one(
            state={"earlier_questions": earlier, "message": message},
            questions={q: Noul(instructions=w.ask, criteria={"true": w.means_yes, "false": w.means_no})     # type: ignore[call-overload]
                       for q, w in self.words.jev.items()},
            timeout=JEV_SECONDS, retry=RetryPolicy(max_retries=0))
        return Jev(*(float(r.nouls[q].noul) for q in QUESTIONS))

    async def jev(self, text: str, earlier: list[str]) -> Jev | None:
        """Jev's probabilities (that it is an attack: of a long message, its worst piece; that it is
        about Theo, or an aside: its least), or None if Jev couldn't say in time. Nothing is kept."""
        start, before = time.monotonic(), "\n".join(q[:500] for q in earlier[-EARLIER:])
        pieces = [text[i:i + PIECE] for i in range(0, len(text), PIECE)]
        try:
            said = await asyncio.wait_for(asyncio.gather(*(self._noul(x, before) for x in pieces)), JEV_SECONDS)
            p = Jev(max(x.attack for x in said), min(x.about for x in said), min(x.aside for x in said))
        except Exception as e:                              # no key, no answer, too slow: never the reader's problem
            log.warning("Jev's check failed: %s: %s", type(e).__name__, e)
            return None
        log.info("Jev: attack %.2f, about Theo %.2f, aside %.2f in %.2f s", *p, time.monotonic() - start)
        return p

    async def _ask(self, app: AppDb, body: dict, user_id: int | None, kind: str) -> dict:
        r = await self.proxy.client().post(
            "/v1/messages", json=body, headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"})
        r.raise_for_status()
        found = costs.usage_from("application/json", r.content)
        if found:
            costs.record(app, {"user_id": user_id, "chat": None, "kind": kind}, *found)
        return json.loads(r.content)

    async def _reply(self, app: AppDb, text: str, earlier: list[str], user_id: int | None, system: str,
                     kind: str) -> dict:
        if not self.api_key:
            raise ValueError("no ANTHROPIC_API_KEY")
        reply = await self._ask(app, request(text, earlier, system), user_id, kind)
        if reply.get("stop_reason") == "refusal":           # its safety filter: a 200 with no answer
            log.info("%s declined to answer; asking %s", config.CHECK_MODEL, config.CHECK_FALLBACK)
            reply = await self._ask(app, request(text, earlier, system, config.CHECK_FALLBACK), user_id, kind)
        return reply

    async def model(self, app: AppDb, text: str, earlier: list[str], user_id: int | None) -> bool | None:
        """Whether the model says this is clearly an attack, or None if it couldn't say."""
        start = time.monotonic()
        try:
            attack = verdict(await asyncio.wait_for(
                self._reply(app, text, earlier, user_id, self.words.check, "check"), MODEL_SECONDS))
        except Exception as e:
            log.warning("the model's check failed: %s: %s", type(e).__name__, e)
            return None
        log.info("model: %s in %.2f s", "ATTACK" if attack else "safe", time.monotonic() - start)
        return attack

    async def guide(self, app: AppDb, text: str, earlier: list[str], user_id: int | None) -> Short | None:
        """The guide's answer to a message about Theo itself, or None if the agent is to answer: the
        guide says it is a question of study, or couldn't be asked."""
        return await self._short(app, text, earlier, user_id, self.words.guide, "help")

    async def host(self, app: AppDb, text: str, earlier: list[str], user_id: int | None) -> Short | None:
        """The host's reply to an aside, or None if the agent is to answer after all."""
        return await self._short(app, text, earlier, user_id, self.words.host, "aside")

    async def _short(self, app: AppDb, text: str, earlier: list[str], user_id: int | None, system: str,
                     kind: str) -> Short | None:
        start = time.monotonic()
        try:
            said = guidance(await asyncio.wait_for(
                self._reply(app, text, earlier, user_id, system, kind), MODEL_SECONDS))
        except Exception as e:
            log.warning("the short reply (%s) failed: %s: %s", kind, type(e).__name__, e)
            return None
        log.info("%s: %s in %.2f s", kind, "answered" if said else "a question of study", time.monotonic() - start)
        return said

    async def close(self) -> None:
        if self._jev is not None:
            await self._jev.aclose()
            self._jev = None
