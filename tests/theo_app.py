"""The Theo app the API tests call, and how a test changes its settings.

    from tests.theo_app import app, configure

The app is built once, with sign-in off and the rest as the environment has it; tests/conftest.py
turns sign-in off again before each test. A test that needs another setting changes it for itself:
configure(monkeypatch, auth=True) is undone when the test ends."""

from __future__ import annotations

from dataclasses import replace

from theo import settings as theo_settings
from theo.api import create_app

app = create_app(replace(theo_settings.load(), auth=False))


def configure(monkeypatch, **changes) -> None:
    """Run the app with these settings changed (fields of theo.settings.Settings), for this test."""
    # app.state keeps its values in a dictionary; monkeypatch can't restore one set as an attribute
    monkeypatch.setitem(app.state._state, "settings", replace(theo_settings.of(app), **changes))
