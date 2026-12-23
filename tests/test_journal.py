"""Readers' journals (theo.journal, /api/journal): kept apart from everyone else's, and nothing lost
when an entry is saved twice or from two devices."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from theo import accounts
from theo import journal as store
from tests.theo_app import app, app_db, configure, journal_db

ID = "a" * 32
ROMANS = {"book": "Romans", "chapter": 8, "first": 28, "last": 30}


@pytest.fixture(autouse=True)
def sign_in_on(monkeypatch, tmp_path):
    configure(monkeypatch, auth=True, data=tmp_path)


def client_for(username, role="friend"):
    accounts.create_user(app_db(), username, username.title(), "correct horse battery", role)
    c = TestClient(app)
    assert c.post("/api/login", json={"username": username, "password": "correct horse battery"}).status_code == 200
    return c


def put(c, text="All things work together.", revision=0, entry_id=ID, passages=(ROMANS,)):
    return c.put(f"/api/journal/{entry_id}", json={"passages": list(passages), "text": text, "revision": revision})


def listed(c):
    return c.get("/api/journal").json()["entries"]


def test_write_read_change_and_delete():
    anna = client_for("anna")
    r = anna.get("/api/journal")
    assert r.json()["entries"] == [] and r.headers["cache-control"] == "no-store"
    assert r.json()["books"][0] == "Genesis" and "1 Corinthians" in r.json()["books"] and len(r.json()["books"]) == 66
    first = put(anna).json()
    assert (first["revision"], first["passages"]) == (1, [ROMANS])
    assert put(anna, "Changed.", 1).json()["revision"] == 2
    assert [e["text"] for e in listed(anna)] == ["Changed."]
    assert anna.delete(f"/api/journal/{ID}").status_code == 200
    assert listed(anna) == [] and anna.delete(f"/api/journal/{ID}").status_code == 404


def test_nobody_else_sees_or_touches_an_entry():
    anna, ben, owner = client_for("anna"), client_for("ben"), client_for("owner", "owner")
    put(anna, "A private prayer.")
    for other in (ben, owner):
        assert listed(other) == []
        assert other.delete(f"/api/journal/{ID}").status_code == 404
        r = put(other, "Mine now.", 1)                       # no such entry of theirs
        assert r.status_code == 409 and r.json()["current"] is None and "prayer" not in r.text
        assert put(other, "Their own, by chance the same ID.").status_code == 200
        assert other.delete("/api/journal").json() == {"deleted": 1}
    assert [e["text"] for e in listed(anna)] == ["A private prayer."]
    nobody = TestClient(app)
    assert nobody.get("/api/journal").status_code == put(nobody).status_code == 401
    assert nobody.delete("/api/journal").status_code == nobody.delete(f"/api/journal/{ID}").status_code == 401


def test_an_older_copy_never_overwrites_a_newer_one():
    anna = client_for("anna")
    put(anna, "First.")
    put(anna, "From the phone.", 1)
    r = put(anna, "From the laptop.", 1)
    assert r.status_code == 409 and r.json()["current"]["text"] == "From the phone."
    assert put(anna, "A new one under an old ID.", 0).status_code == 409
    assert [e["text"] for e in listed(anna)] == ["From the phone."]


def test_a_save_sent_twice_is_one_entry():
    anna = client_for("anna")
    assert put(anna).json() == put(anna).json()
    assert len(listed(anna)) == 1


def test_what_an_entry_may_hold(monkeypatch):
    anna = client_for("anna")
    chapter = {"book": "Psalm", "chapter": 119, "first": None, "last": None}
    assert put(anna, passages=[]).status_code == 200                                 # on no passage
    assert put(anna, entry_id="b" * 32, passages=[chapter, ROMANS]).status_code == 200
    for bad in ({**ROMANS, "book": "Hezekiah"}, {**ROMANS, "last": None}, {**ROMANS, "first": 31}, {**ROMANS, "chapter": 0}):
        assert put(anna, entry_id="c" * 32, passages=[bad]).status_code == 422
    assert put(anna, " \n ", entry_id="c" * 32).status_code == 400
    assert put(anna, "x" * 50_001, entry_id="c" * 32).status_code == 422
    assert put(anna, entry_id="short").status_code == 422
    monkeypatch.setattr(store, "MAX_ENTRIES", 2)
    assert put(anna, entry_id="c" * 32).status_code == 400
    assert put(anna, "Still changeable.", 1, "b" * 32, [chapter]).status_code == 200


def test_each_reader_has_their_own_template():
    anna, ben = client_for("anna"), client_for("ben")
    template = lambda c: c.get("/api/journal").json()["template"]  # noqa: E731
    save = lambda text: anna.put("/api/journal/template", json={"text": text}).status_code  # noqa: E731
    assert template(anna) is None
    assert save("Observe\n\nApply") == 200 and save("Observe\n\nPray") == 200
    assert (template(anna), template(ben)) == ("Observe\n\nPray", None)
    assert save("  ") == 400 and save("x" * 5001) == 422
    assert save(None) == 200 and template(anna) is None
    assert TestClient(app).put("/api/journal/template", json={"text": "x"}).status_code == 401


def test_entries_stay_out_of_the_logs_and_the_other_databases(caplog, tmp_path):
    caplog.set_level(logging.DEBUG)
    anna = client_for("anna")
    put(anna, "xyzzy secret")
    put(anna, "xyzzy conflict", 7)
    anna.put(f"/api/journal/{ID}", json={"passages": "wrong", "text": "xyzzy wrong", "revision": 1})
    assert "xyzzy" not in caplog.text
    holding = {p.name for p in tmp_path.rglob("*") if p.is_file() and b"xyzzy" in p.read_bytes()}
    assert holding == {"journal.db"}
    assert [e["text"] for e in store.entries(journal_db(), accounts.users(app_db())[0]["id"])] == ["xyzzy secret"]


def test_backed_up_but_not_in_git():
    root = Path(__file__).resolve().parents[1]
    assert "journal.db" in (root / "deploy" / "backup.sh").read_text()
    assert "data/journal.db" in (root / ".gitignore").read_text()
