"""What is done with a reader's message before its answer is shown: the gates (theo.gatekeeper)
applied to one message, and the account locked if it is an attack. The owner is treated like anyone
else: someone may have got into that account. A locked owner gets back in from the server
(`theo user disable NAME --enable`).

Jev looks at every message before the agent starts. Unless it raises a flag, the agent starts at
once; where the model is to look too (a new account, say), it does so meanwhile, and the answer is
held back until it has. A flagged message waits for the model's word before the agent sees it.

A message about Theo itself (how to use it, or how it is made) is answered by the guide in the
agent's place, and an aside (the weather, a jibe, a hello) by the host; the same checks for an
attack apply to them."""

from __future__ import annotations

import asyncio
import logging
from contextlib import aclosing
from dataclasses import dataclass

from theo import accounts
from theo.accounts import User
from theo.chat.sessions import Sessions
from theo.gatekeeper import Gatekeeper, Jev, Short
from theo.store import AppDb

log = logging.getLogger("theo.guard")

# What the reader is told (web/src/components/Chat.tsx shows these plainly, by how they begin).
LOCKED = ("This account has been locked, because that message looked like an attempt to break into Theo. "
          "If this is a mistake, contact the person who runs Theo.")
UNCHECKED = "That message couldn't be checked just now, so it wasn't answered. Please try again in a minute."

PAUSED = ("That's several messages now that aren't questions for Theo, so it will take an hour's break from yours. "
          "You can still read the Bible and the library.")


def done(error: str | None) -> dict:
    """The event that ends an answer, for one that ends without the agent's own."""
    return {"type": "done", "answer": "", "read": [], "cost_usd": None, "cached": "none", "error": error}


def _without_agent(error: str | None, answer: str = "") -> dict:
    """The same for a message the agent wasn't given: its conversation doesn't hold this turn
    (web/src/App.tsx)."""
    return done(error) | {"agent": False, "answer": answer}


@dataclass
class Guard:
    """The gates for one message."""
    app: AppDb
    gate: Gatekeeper
    sessions: Sessions
    user: User
    address: str                  # where the message came from, for the admin page
    text: str
    earlier: list[str]            # the chat's questions before it
    new: bool                     # the account is new (accounts.is_new)

    async def _jev(self) -> tuple[bool, bool, Jev | None]:
        """(flagged: wait for the model; whether the model is to look at all; what Jev said)."""
        score = await self.gate.jev(self.text, self.earlier)
        flagged = score is not None and score.attack >= self.gate.words.cutoffs["attack"]
        which = accounts.second_check(self.app)
        return flagged, flagged or score is None or which == "all" or (which == "new" and self.new), score

    async def _attack(self) -> bool | None:
        """The model's word. If it is an attack the account is locked here, at once."""
        attack = await self.gate.model(self.app, self.text, self.earlier, self.user.id)
        if attack:
            accounts.lock(self.app, self.user, self.text, self.address)
            log.warning("account %d locked", self.user.id)
        return attack

    async def _refusal(self) -> str:
        """What to tell the writer of an attack; their other chats are closed."""
        await self.sessions.drop_user(self.user.id)
        return LOCKED

    async def _flagged(self) -> str | None:
        """For a message Jev flagged: why it is refused, or None if the model clears it."""
        attack = await self._attack()
        if attack is None:
            accounts.record_event(self.app, "refused", self.address, self.user.username, self.text)
            return UNCHECKED
        return await self._refusal() if attack else None

    async def screen(self) -> str | None:
        """Both gates, one after the other, for what isn't a chat (a quick explanation): why the
        message is refused, or None."""
        flagged, look, _ = await self._jev()
        if flagged:
            return await self._flagged()
        return await self._refusal() if look and await self._attack() else None

    async def answer(self, s, events):
        """The events of the answer to the message, if it may have one. s: its chat, claimed (busy);
        events: the answer's, which start the agent when first asked for."""
        s.interrupted = False
        try:
            flagged, look, score = await self._jev()
            cutoffs = self.gate.words.cutoffs
            if score and score.about >= cutoffs["about"]:
                events = self._instead(self.gate.guide, s, events)
            elif score and score.aside >= cutoffs["aside"]:
                events = self._instead(self.gate.host, s, events)
            refusal = await self._flagged() if flagged else None
            if refusal or s.interrupted:                    # or Stop was pressed meanwhile
                yield _without_agent(refusal)
                return
            if flagged or not look:
                async for ev in events:
                    yield ev
                return
            attack = False
            async with aclosing(self._alongside(s, events)) as passed:
                async for ev in passed:
                    if ev is None:
                        attack = True
                        break
                    yield ev
            if attack:
                yield _without_agent(await self._refusal())
        finally:
            s.busy = False

    async def _instead(self, short, s, events):
        """What the guide or the host (short) says, or the agent's events if it leaves the message to it."""
        said = await short(self.app, self.text, self.earlier, self.user.id)
        if said or s.interrupted:
            yield _without_agent(None if said else "Stopped.", self._counted(said) if said else "")
            return
        async for ev in events:
            yield ev

    def _counted(self, said: Short) -> str:
        """The reply's words, with the message counted if it wasn't for Theo (accounts.off_subject)."""
        kind = {"OTHER": accounts.ASIDE, "REMARK": accounts.ASIDE, "MADE": accounts.TECHNICAL}.get(said.label)
        if kind and accounts.off_subject(self.app, self.user, kind, self.text, self.address):
            return f"{said.text}\n\n{PAUSED}"
        return said.text

    async def _alongside(self, s, events):
        """The answer's events, held back until the model has looked at the message; None, and no
        more, if it is an attack (the agent is stopped)."""
        async def look() -> bool | None:
            attack = await self._attack()
            if attack:
                await s.interrupt()
            return attack
        task, held = asyncio.create_task(look()), []
        try:
            async for ev in events:
                if not task.done():
                    held.append(ev)
                    continue
                if task.result():
                    break
                for old in held:
                    yield old
                held = []
                yield ev
            if await task:
                yield None
                return
            for old in held:
                yield old
        finally:
            await task                                      # an answer that failed or was left doesn't call it off
