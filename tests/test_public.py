"""Public links (theo.public): a conversation up to one answer, at /pub/<key>, readable without
signing in, built from the chat's transcript."""

import json

import pytest
from fastapi.testclient import TestClient

from theo import accounts, public
from tests.theo_app import app, configure, data_dir

SID = "11111111-2222-3333-4444-555555555555"
FIRST = """Justification is God's act of declaring a sinner righteous. <script>alert(1)</script>

## Sources

- [Westminster Confession 11.1](#node:wcf.11.1)
"""


def line(kind, content):
    return json.dumps({"type": kind, "message": {"content": content}, "timestamp": "2026-12-02T20:00:00Z"})


def transcript(path, turns):
    """A Claude Code transcript: each (question, answer) as a user and an assistant message."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(line("user", q) + "\n" + line("assistant", [{"type": "text", "text": a}])
                              for q, a in turns) + "\n")


@pytest.fixture(autouse=True)
def setup(monkeypatch, tmp_path):
    configure(monkeypatch, data=tmp_path)
    configure(monkeypatch, claude_home=tmp_path / "claude")
    transcript(tmp_path / "claude" / "projects" / "study" / f"{SID}.jsonl", [
        ("What is justification?", FIRST),
        ("And sanctification?", "Sanctification is God's work of making us holy."),
        ("Go deeper on my question: \"And sanctification?\". Give it a thorough look…", "The thorough version."),
        ("Is it ever finished?", "Not in this life (WCF 13.2)."),
    ])


def share(c, question, **kw):
    return c.post("/api/public", json={"conversation": SID, "question": question, **kw})


def test_the_conversation_up_to_an_answer():
    c = TestClient(app)                                         # the local owner (no sign-in)
    assert c.get("/api/public/preview", params={"conversation": SID, "question": "Is it ever finished?"}).json() == \
        {"questions": ["What is justification?", "And sanctification?", "Is it ever finished?"]}
    r = share(c, "And sanctification?").json()
    assert public.KEY.match(r["key"]) and r["url"].endswith(f"/pub/{r['key']}")
    assert share(c, "And sanctification?").json()["key"] == r["key"]          # the same: the same link
    page = TestClient(app).get(r["path"])
    assert page.status_code == 200 and page.headers["x-robots-tag"] == "noindex"
    t = page.text
    assert "<h1>What is justification?</h1>" in t and '<h2 class="q">And sanctification?</h2>' in t
    assert "making us holy" in t and "Is it ever finished" not in t            # nothing after it
    assert "<li>Westminster Confession 11.1</li>" in t and "#node:" not in t   # app links: plain text
    assert "<script>alert" not in t and "&lt;script&gt;" in t                    # the model's HTML: text
    assert 'property="og:title" content="What is justification?"' in t


def test_just_the_one_answer_or_its_go_deeper_version():
    c = TestClient(app)
    t = TestClient(app).get(share(c, "And sanctification?", earlier=False, extended=True).json()["path"]).text
    assert "<h1>And sanctification?</h1>" in t and "The thorough version." in t
    assert "declaring a sinner" not in t and "Go deeper on my question" not in t
    assert share(c, "Never asked").status_code == 409


def test_only_its_reader_publishes_and_unpublishes(monkeypatch):
    configure(monkeypatch, auth=True)
    accounts.create_user(data_dir(), "owner", "Owner", "owner password", role="owner")
    anna = accounts.create_user(data_dir(), "anna", "Anna", "a long password")
    accounts.create_user(data_dir(), "ruth", "Ruth", "ruth's password")
    accounts.record_chat(data_dir(), SID, anna)
    clients = {}
    for name, pw in (("owner", "owner password"), ("anna", "a long password"), ("ruth", "ruth's password")):
        clients[name] = TestClient(app)
        clients[name].post("/api/login", json={"username": name, "password": pw})
    assert share(clients["ruth"], "What is justification?").status_code == 404     # not her chat
    key = share(clients["anna"], "Is it ever finished?").json()["key"]
    assert TestClient(app).get(f"/pub/{key}").status_code == 200                    # no sign-in needed
    mine = clients["anna"].get("/api/public/mine").json()["pages"]
    assert [(p["key"], p["questions"], p["last"]) for p in mine] == [(key, 3, "Is it ever finished?")]
    assert mine[0]["url"].endswith(key)
    assert clients["anna"].get("/api/public/mine", params={"conversation": SID}).json()["pages"][0]["key"] == key
    assert clients["anna"].get("/api/public/mine", params={"conversation": "other"}).json()["pages"] == []
    assert clients["ruth"].get("/api/public/mine").json()["pages"] == []
    assert [p["name"] for p in clients["owner"].get("/api/admin/public").json()["pages"]] == ["Anna"]
    assert clients["ruth"].delete(f"/api/public/{key}").status_code == 404
    assert clients["anna"].delete(f"/api/public/{key}").status_code == 200
    assert TestClient(app).get(f"/pub/{key}").status_code == 404
    key = share(clients["anna"], "What is justification?").json()["key"]
    assert clients["owner"].delete(f"/api/public/{key}").status_code == 200        # the owner may
    assert TestClient(app).get("/pub/NOT-A-KEY").status_code == 404


def test_the_owner_chooses_the_front_pages_examples(monkeypatch):
    configure(monkeypatch, auth=True)
    accounts.create_user(data_dir(), "owner", "Owner", "owner password", role="owner")
    anna = accounts.create_user(data_dir(), "anna", "Anna", "a long password")
    accounts.record_chat(data_dir(), SID, anna)
    owner, a = TestClient(app), TestClient(app)
    owner.post("/api/login", json={"username": "owner", "password": "owner password"})
    a.post("/api/login", json={"username": "anna", "password": "a long password"})
    k1 = share(a, "Is it ever finished?").json()["key"]
    k2 = share(a, "What is justification?", earlier=False).json()["key"]
    visitor = TestClient(app)                                                   # signed out
    assert visitor.get("/api/public/featured").json() == {"pages": []}
    assert a.put(f"/api/admin/public/{k2}/featured", json={"on": True}).status_code == 403   # owner only
    for k in (k2, k1, k2):                                                       # choosing again keeps its place
        assert owner.put(f"/api/admin/public/{k}/featured", json={"on": True}).status_code == 200
    assert visitor.get("/api/public/featured").json()["pages"] == [
        {"key": k2, "question": "What is justification?", "questions": 1},
        {"key": k1, "question": "What is justification?", "questions": 3}]
    assert [p["featured"] for p in owner.get("/api/admin/public").json()["pages"]] == [1, 2]   # k2 newest; chosen first
    owner.put(f"/api/admin/public/{k2}/featured", json={"on": False})
    assert [p["key"] for p in visitor.get("/api/public/featured").json()["pages"]] == [k1]
    assert owner.put("/api/admin/public/zzzzzzzz/featured", json={"on": True}).status_code == 404


def test_a_map_in_an_answer_is_a_line_of_text_on_the_public_page():
    md = "Paul went on.\n\n```map\ntitle: The second journey\nroute: antioch-1, derbe\nplaces: red-sea\n```\n"
    t = public._for_visitors(md)
    assert "```" not in t
    assert "*Map: The second journey (Antioch → Derbe; Red Sea). Shown as a map in Theo.*" in t
