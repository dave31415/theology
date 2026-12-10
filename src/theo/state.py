"""What a running Theo keeps in memory: one AppState per app.

theo.api.create_app makes it and keeps it on the app; a route asks for it with
Depends(theo.routes.auth.app_state) and passes the part a function needs. Nothing here is saved:
a restart begins empty. What is kept on disk has its own module (theo.accounts, theo.llm.costs, ...)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from theo.chat.sessions import Sessions
from theo.llm.llmproxy import Proxy
from theo.settings import Settings
from theo.store import Databases, open_databases
from theo.scripture.summaries import Jobs


@dataclass
class AppState:
    proxy: Proxy                 # the API pass-through: its secret paths, cache counts, connection
    sessions: Sessions           # the chats open now
    jobs: Jobs                   # chapter summaries and quick explanations being written
    # client address -> when its recent failed sign-ins were (theo.routes.auth)
    sign_in_failures: dict[str, list[float]] = field(default_factory=dict)
    # reader -> when their recent passage lookups by description were (theo.scripture.lookup)
    lookups_used: dict[int, deque] = field(default_factory=dict)
    # (index build, hidden works) -> the Sources page's data (theo.routes.library)
    library_cache: dict[tuple[str, frozenset[str]], dict] = field(default_factory=dict)
    # data folder -> Theo's databases in it (theo.store); the tests move the folder
    _databases: dict[Path, Databases] = field(default_factory=dict)

    def databases(self, data_dir: Path) -> Databases:
        if data_dir not in self._databases:
            self._databases[data_dir] = open_databases(data_dir)
        return self._databases[data_dir]


def create(settings: Settings) -> AppState:
    proxy = Proxy(settings.llm_base, settings.upstream)
    return AppState(proxy=proxy, sessions=Sessions(proxy), jobs=Jobs(proxy))


def of(app) -> AppState:
    """The state of this app (FastAPI), as create_app stored it."""
    return app.state.theo
