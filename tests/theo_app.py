"""The Theo app the API tests call, and how a test changes its settings.

    from tests.theo_app import app, configure, state

The app is built once, with sign-in off and the rest as the environment has it; tests/conftest.py
turns sign-in off again before each test. A test that needs another setting changes it for itself:
configure(monkeypatch, auth=True) is undone when the test ends."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from theo import settings as theo_settings
from theo import state as theo_state
from theo.api import create_app
from theo.store import AppDb, Databases

app = create_app(replace(theo_settings.load(), auth=False))
state = theo_state.of(app)       # what the app keeps in memory: its chats, the API pass-through, ...


def configure(monkeypatch, **changes) -> None:
    """Run the app with these settings changed (fields of theo.settings.Settings), for this test."""
    # app.state keeps its values in a dictionary; monkeypatch can't restore one set as an attribute
    monkeypatch.setitem(app.state._state, "settings", replace(theo_settings.of(app), **changes))


def data_dir() -> Path:
    """Where the app keeps its files now (a test moves it with configure(monkeypatch, data=...))."""
    return theo_settings.of(app).data


def index_db() -> Path:
    """The library's index the app reads: the fixture library's."""
    return theo_settings.of(app).index_db


def dbs() -> Databases:
    """The app's databases (theo.store), in the data folder it uses now."""
    return state.databases(data_dir())


def app_db() -> AppDb:
    return dbs().app
