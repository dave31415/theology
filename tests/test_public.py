"""Public links (theo.public): a snapshot of an answer at /pub/<key>, readable without signing in."""

import pytest
from fastapi.testclient import TestClient

from theo import accounts, public
from theo.api import app
from theo.routes.chat import sessions

ANSWER = """Justification is God's act of declaring a sinner righteous.

**WCF 11.1**: those whom God effectually calleth he also freely justifieth. <script>alert(1)</script>

## Sources

- [Westminster Confession 11.1](#node:wcf.11.1)
"""


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts.paths, "DATA", tmp_path)


def chat_with_answer(c: TestClient, question="What is justification?") -> str:
    sid = c.post("/api/sessions").json()["id"]
    sessions.get(sid).answers[0] = {"question": question, "answer": ANSWER, "kind": "answer"}
    return sid


def test_publish_and_read_without_signing_in():
    c = TestClient(app)                                        # the local owner (no sign-in)
    sid = chat_with_answer(c)
    r = c.post(f"/api/sessions/{sid}/public", json={"turn": 0, "question": "What is justification?"}).json()
    assert public.KEY.match(r["key"]) and r["path"] == f"/pub/{r['key']}" and r["url"].endswith(r["path"])
    again = c.post(f"/api/sessions/{sid}/public", json={"turn": 0, "question": "What is justification?"})
    assert again.json()["key"] == r["key"]                     # the same answer: the same link
    page = TestClient(app).get(r["path"])
    assert page.status_code == 200 and page.headers["x-robots-tag"] == "noindex"
    t = page.text
    assert "<h1>What is justification?</h1>" in t and "declaring a sinner righteous" in t
    assert "<li>Westminster Confession 11.1</li>" in t and "#node:" not in t   # app links: plain text
    assert "<script>alert" not in t and "&lt;script&gt;" in t                    # the model's HTML: text
    assert 'property="og:title" content="What is justification?"' in t and 'name="robots" content="noindex"' in t
    assert public.get(r["key"])["views"] == 1


def test_only_what_the_server_recorded_can_be_published():
    c = TestClient(app)
    sid = chat_with_answer(c)
    assert c.post(f"/api/sessions/{sid}/public", json={"turn": 0, "question": "Something else"}).status_code == 409
    assert c.post(f"/api/sessions/{sid}/public", json={"turn": 3, "question": "What is justification?"}).status_code == 409


def test_unpublish_by_its_maker_or_the_owner(monkeypatch):
    monkeypatch.setenv("THEO_AUTH", "on")
    accounts.create_user("owner", "Owner", "owner password", role="owner")
    accounts.create_user("anna", "Anna", "a long password")
    accounts.create_user("ruth", "Ruth", "ruth's password")
    clients = {}
    for name, pw in (("owner", "owner password"), ("anna", "a long password"), ("ruth", "ruth's password")):
        clients[name] = TestClient(app)
        clients[name].post("/api/login", json={"username": name, "password": pw})
    sid = chat_with_answer(clients["anna"])
    key = clients["anna"].post(f"/api/sessions/{sid}/public", json={"turn": 0, "question": "What is justification?"}).json()["key"]
    assert TestClient(app).get(f"/pub/{key}").status_code == 200                   # no sign-in needed
    pages = clients["owner"].get("/api/admin/public").json()["pages"]
    assert [(p["key"], p["name"]) for p in pages] == [(key, "Anna")]
    assert clients["ruth"].delete(f"/api/public/{key}").status_code == 404          # not hers
    assert clients["anna"].delete(f"/api/public/{key}").status_code == 200
    assert TestClient(app).get(f"/pub/{key}").status_code == 404
    sid = chat_with_answer(clients["anna"], "Again?")
    key = clients["anna"].post(f"/api/sessions/{sid}/public", json={"turn": 0, "question": "Again?"}).json()["key"]
    assert clients["owner"].delete(f"/api/public/{key}").status_code == 200        # the owner may
    assert TestClient(app).get("/pub/NOT-A-KEY").status_code == 404
