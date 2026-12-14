"""Releases of the library (st.release): publishing, the pointer's compare-and-swap, pulling with
its checks, the three-way merge of the working set, and pruning. All on a folder standing in for
the bucket; the S3 store is tested against a stub of its client."""

from __future__ import annotations

import json
import shutil
import sqlite3
import threading
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from botocore.exceptions import ClientError
from typer.testing import CliRunner

from st.errors import NotFound, NotReady, StError
from st.index import vectors as V
from st.release import model
from st.release.__main__ import app, open_store
from st.release.model import POINTER, Library, Manifest, digest, read_manifest, read_pointer
from st.release.publish import GRACE, Author, Refused, make_live, prune, publish
from st.release.pull import plan_merge, pull
from st.release.s3 import S3Store
from st.release.store import ABSENT, Conflict, FolderStore
from st.release.transfer import Corrupt
from st.settings import Settings, load

AUTHOR = Author("tester@here", "0" * 40, False)
T0 = datetime.now(UTC)


def reindex(lib: Library) -> None:
    """What `st index` does, as far as a release can tell: a new build of the index, and vectors
    that belong to it."""
    build = uuid.uuid4().hex
    db = sqlite3.connect(lib.index_db)
    db.execute("UPDATE meta SET value = ? WHERE key = 'build_id'", (build,))
    db.commit()
    db.close()
    out, vecs = V.files(lib.index_db)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out, build_id=np.array(build))
    vecs.write_bytes(build.encode() * 100)


def machine(root: Path, texts: dict[str, str] | None = None, books: dict[str, str] | None = None) -> Library:
    """A machine with its own library, built there."""
    lib = Library(root / "data" / "theology.db", root / "texts", root / "data" / "books")
    lib.index_db.parent.mkdir(parents=True)
    shutil.copyfile(load().index_db, lib.index_db)
    reindex(lib)
    for folder, files in ((lib.texts, texts or {}), (lib.books, books or {})):
        for path, text in files.items():
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_text(text)
    return lib


def empty(root: Path) -> Library:
    """A machine with no library yet."""
    return Library(root / "data" / "theology.db", root / "texts", root / "data" / "books")


def files(lib: Library) -> dict[str, str]:
    """Every file of a library, by hash."""
    out = {"index": digest(lib.index_db).sha256}
    out |= {f"vectors/{p.name}": digest(p).sha256 for p in V.files(lib.index_db)}
    out |= {f"texts/{k}": b.sha256 for k, b in model.hash_tree(lib.texts).items()}
    out |= {f"books/{k}": b.sha256 for k, b in model.hash_tree(lib.books).items()}
    return out


@pytest.fixture
def store(tmp_path) -> FolderStore:
    return FolderStore(tmp_path / "bucket")


@pytest.fixture
def mac(tmp_path) -> Library:
    return machine(tmp_path / "mac", {"theology/Hodge.pdf": "hodge", "README.md": "ours, in git"},
                   {"theology/hodge/vol1.md": "# Hodge"})


def test_publish_then_pull_on_a_new_machine(store, mac, tmp_path):
    said: list[str] = []
    m = publish(store, mac, AUTHOR, T0, say=said.append)
    pointer, _ = read_pointer(store)
    assert pointer.release == m.id and pointer.history == (m.id,)
    assert m.built_on is None and m.by == "tester@here" and m.commit == "0" * 40 and m.build_id == mac.build_id()
    assert "README.md" not in m.texts                                # the project's own, kept in git
    assert mac.state().manifest.id == m.id and not mac.incoming.exists()
    assert any("100%" in line for line in said) and said[-1] == f"Release {m.id} is live."

    server = empty(tmp_path / "server")
    r = pull(store, server)
    assert (r.index, r.fetched, r.conflicts, r.reindex) == ("fetched", 2, [], False)
    want = files(mac)
    del want["texts/README.md"]
    assert files(server) == want
    assert V.current(server.index_db) and not server.incoming.exists()
    assert pull(store, server).index == "same"                       # nothing to download the second time


def test_the_index_is_stored_compressed_and_files_once_each(store, mac):
    (mac.texts / "copy.pdf").write_text("hodge")                     # the same content as Hodge.pdf
    m = publish(store, mac, AUTHOR, T0)
    blobs = {o.key: o.size for o in store.objects("blobs/")}
    assert len(blobs) == len(m.blobs()) == 5                         # index, two vector files, one text, one book
    assert blobs[m.index.key] < m.index.size and m.index.key.endswith(".zst")
    before = {o.key: o.modified for o in store.objects("blobs/")}
    (mac.books / "theology/hodge/vol2.md").write_text("# Hodge, vol. 2")
    publish(store, mac, AUTHOR, T0 + timedelta(minutes=1))
    after = {o.key: o.modified for o in store.objects("blobs/")}
    assert len(after) == 6 and all(after[k] == t for k, t in before.items())     # only the new book was sent


def test_publishing_again_with_nothing_new_makes_no_release(store, mac):
    m = publish(store, mac, AUTHOR, T0)
    said: list[str] = []
    assert publish(store, mac, AUTHOR, T0 + timedelta(minutes=1), say=said.append).id == m.id
    assert "Nothing new" in said[-1] and len(list(store.objects("releases/"))) == 1


def test_a_library_must_be_ready_to_publish(store, mac, tmp_path):
    with pytest.raises(NotReady, match="No index"):
        publish(store, empty(tmp_path / "new"), AUTHOR, T0)
    V.files(mac.index_db)[1].unlink()
    with pytest.raises(NotReady, match="vectors are out of date"):
        publish(store, mac, AUTHOR, T0)
    assert read_pointer(store) == (None, ABSENT)


def test_a_stale_publish_is_refused(store, mac, tmp_path):
    first = publish(store, mac, AUTHOR, T0)
    dev = empty(tmp_path / "dev")
    pull(store, dev)
    (dev.books / "theology/owen.md").write_text("# Owen")
    reindex(dev)
    second = publish(store, dev, AUTHOR, T0 + timedelta(minutes=1))
    assert second.built_on == first.id

    (mac.books / "theology/calvin.md").write_text("# Calvin")        # meanwhile, on the Mac
    reindex(mac)
    with pytest.raises(Refused, match=f"live release is {second.id}.*built on {first.id}"):
        publish(store, mac, AUTHOR, T0 + timedelta(minutes=2))
    assert read_pointer(store)[0].release == second.id
    assert len(list(store.objects("releases/"))) == 2                # nothing was uploaded for it

    forced = publish(store, mac, AUTHOR, T0 + timedelta(minutes=3), force=True)
    assert read_pointer(store)[0].history == (forced.id, second.id, first.id)
    assert "theology/owen.md" not in forced.books                    # what --force says it drops


def test_a_machine_with_its_own_library_cannot_publish_over_someone_elses(store, mac, tmp_path):
    publish(store, mac, AUTHOR, T0)
    other = machine(tmp_path / "other")
    with pytest.raises(Refused, match="built on no release"):
        publish(store, other, AUTHOR, T0)


class Interrupted(FolderStore):
    """A store where someone else gets their pointer write in just before ours."""

    def __init__(self, root: Path, meanwhile):
        super().__init__(root)
        self.meanwhile = meanwhile

    def write(self, key, data, expect=None):
        if key == POINTER and self.meanwhile:
            meanwhile, self.meanwhile = self.meanwhile, None
            meanwhile()
        super().write(key, data, expect)


def test_two_publishers_at_once_exactly_one_wins(store, mac, tmp_path):
    base = publish(store, mac, AUTHOR, T0)
    a, b = empty(tmp_path / "a"), empty(tmp_path / "b")
    for lib, book in ((a, "owen"), (b, "calvin")):
        pull(store, lib)
        (lib.books / f"{book}.md").write_text(f"# {book}")
        reindex(lib)
    won: list[Manifest] = []
    racing = Interrupted(store.root, lambda: won.append(publish(store, b, AUTHOR, T0 + timedelta(minutes=1))))
    with pytest.raises(Refused, match=r"Someone else published .* was not made live"):
        publish(racing, a, AUTHOR, T0 + timedelta(minutes=1))
    pointer, _ = read_pointer(store)
    assert pointer.release == won[0].id and pointer.history == (won[0].id, base.id)
    assert a.state().manifest.id == base.id                          # A still knows it is built on the old one

    # A does what the message says: pulls B's, rebuilds, publishes. Both books are in the result.
    r = pull(store, a)
    assert (r.index, r.fetched, r.reindex) == ("kept", 1, True)
    with pytest.raises(Refused, match="run `uv run st index`"):
        publish(store, a, AUTHOR, T0 + timedelta(minutes=2))
    reindex(a)
    merged = publish(store, a, AUTHOR, T0 + timedelta(minutes=3))
    assert {"owen.md", "calvin.md"} <= set(merged.books) and merged.built_on == won[0].id


def test_many_publishers_in_threads_one_winner_and_a_whole_release(store, mac, tmp_path):
    publish(store, mac, AUTHOR, T0)
    libs = [empty(tmp_path / f"m{i}") for i in range(6)]
    for i, lib in enumerate(libs):
        pull(store, lib)
        (lib.books / f"book{i}.md").write_text(f"# {i}")
        reindex(lib)
    start, outcomes = threading.Barrier(len(libs)), []

    def go(lib):
        start.wait()
        try:
            outcomes.append(publish(store, lib, AUTHOR, T0 + timedelta(minutes=1)))
        except Refused as e:
            outcomes.append(e)

    threads = [threading.Thread(target=go, args=(lib,)) for lib in libs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    winners = [o for o in outcomes if isinstance(o, Manifest)]
    assert len(winners) == 1 and len(outcomes) == len(libs)
    assert read_pointer(store)[0].release == winners[0].id
    fresh = empty(tmp_path / "fresh")
    pull(store, fresh)                                               # every file of the winner is there and right
    assert digest(fresh.index_db).sha256 == winners[0].index.sha256


def test_a_corrupt_download_changes_nothing(store, mac, tmp_path):
    publish(store, mac, AUTHOR, T0)
    server = empty(tmp_path / "server")
    pull(store, server, working_set=False)
    before = files(server)
    (mac.books / "new.md").write_text("# New")
    reindex(mac)
    m = publish(store, mac, AUTHOR, T0 + timedelta(minutes=1))

    good = (store.root / m.index.key).read_bytes()
    other = next(b for b in m.vectors.values())
    shutil.copyfile(store.root / other.key, store.root / m.index.key)             # not zstd at all
    with pytest.raises(Corrupt, match="didn't arrive whole"):
        pull(store, server, working_set=False)
    (store.root / m.index.key).write_bytes((store.root / before_index_key(store, m)).read_bytes())   # the old index
    with pytest.raises(Corrupt, match="doesn't match its checksum"):
        pull(store, server, working_set=False)
    assert files(server) == before and not server.incoming.exists()
    assert server.state().manifest.id != m.id

    (store.root / m.index.key).write_bytes(good)
    assert pull(store, server, working_set=False).index == "fetched"
    assert digest(server.index_db).sha256 == m.index.sha256


def before_index_key(store: FolderStore, latest: Manifest) -> str:
    """The key of the index of the release before `latest`."""
    return read_manifest(store, latest.built_on).index.key


def test_a_corrupt_text_is_not_written(store, mac, tmp_path):
    m = publish(store, mac, AUTHOR, T0)
    (store.root / m.texts["theology/Hodge.pdf"].key).write_text("not hodge")
    dev = empty(tmp_path / "dev")
    with pytest.raises(Corrupt, match="Hodge.pdf doesn't match"):
        pull(store, dev)
    assert not (dev.texts / "theology/Hodge.pdf").exists() and dev.state() is None


def test_a_release_missing_a_file_says_so(store, mac, tmp_path):
    m = publish(store, mac, AUTHOR, T0)
    (store.root / m.index.key).unlink()
    with pytest.raises(StError, match="release is incomplete"):
        pull(store, empty(tmp_path / "server"))


def test_pull_needs_room_for_a_second_copy(store, mac, tmp_path, monkeypatch):
    publish(store, mac, AUTHOR, T0)
    monkeypatch.setattr(shutil, "disk_usage", lambda _: shutil._ntuple_diskusage(10, 9, 1))
    server = empty(tmp_path / "server")
    with pytest.raises(StError, match="Not enough room"):
        pull(store, server)
    assert not server.index_db.exists()


def test_pull_never_overwrites_an_unpublished_library_unasked(store, mac, tmp_path):
    publish(store, mac, AUTHOR, T0)
    dev = empty(tmp_path / "dev")
    pull(store, dev)
    (mac.texts / "theology/Owen.pdf").write_text("owen")             # the Mac publishes a new book
    (mac.books / "theology/owen.md").write_text("# Owen")
    reindex(mac)
    second = publish(store, mac, AUTHOR, T0 + timedelta(minutes=1))

    (dev.books / "theology/hodge/vol1.md").write_text("# Hodge, corrected here")
    reindex(dev)                                                      # … while dev rebuilt its own
    mine = digest(dev.index_db).sha256
    with pytest.raises(Refused, match="--replace"):
        pull(store, dev, working_set=False)
    r = pull(store, dev)
    assert (r.index, r.fetched, r.conflicts, r.reindex) == ("kept", 2, [], True)
    assert digest(dev.index_db).sha256 == mine
    assert (dev.books / "theology/owen.md").read_text() == "# Owen"
    assert (dev.books / "theology/hodge/vol1.md").read_text() == "# Hodge, corrected here"     # only changed here

    r = pull(store, dev, replace=True)
    assert (r.index, r.reindex) == ("fetched", False) and digest(dev.index_db).sha256 == second.index.sha256
    assert (dev.books / "theology/hodge/vol1.md").read_text() == "# Hodge, corrected here"     # the books stay merged


def test_a_file_changed_on_both_sides_is_kept_and_reported(store, mac, tmp_path):
    publish(store, mac, AUTHOR, T0)
    dev = empty(tmp_path / "dev")
    pull(store, dev)
    (mac.books / "theology/hodge/vol1.md").write_text("# Hodge, the Mac's")
    (mac.texts / "theology/Hodge.pdf").unlink()                      # and the Mac drops a text
    reindex(mac)
    publish(store, mac, AUTHOR, T0 + timedelta(minutes=1))
    (dev.books / "theology/hodge/vol1.md").write_text("# Hodge, dev's")
    r = pull(store, dev)
    assert r.conflicts == ["books/theology/hodge/vol1.md"] and r.removed == 1
    assert (dev.books / "theology/hodge/vol1.md").read_text() == "# Hodge, dev's"
    assert not (dev.texts / "theology/Hodge.pdf").exists()


def test_plan_merge():
    b = lambda s: model.Blob(s, 1)
    plan = plan_merge(base={"same": b("1"), "theirs": b("1"), "mine": b("1"), "both": b("1"), "agree": b("1"),
                            "gone": b("1"), "dropped-here": b("1"), "gone-changed": b("1")},
                      theirs={"same": b("1"), "theirs": b("2"), "mine": b("1"), "both": b("2"), "agree": b("2"),
                              "new": b("9"), "dropped-here": b("1"), "new-both": b("2")},
                      mine={"same": b("1"), "theirs": b("1"), "mine": b("3"), "both": b("3"), "agree": b("2"),
                            "gone": b("1"), "local-only": b("7"), "gone-changed": b("5"), "new-both": b("3")})
    assert plan.fetch == {"theirs": b("2"), "new": b("9")}
    assert plan.remove == ["gone"]
    assert plan.conflicts == ["both", "gone-changed", "new-both"]


def test_an_index_only_pull_then_a_full_one_fetches_the_working_set(store, mac, tmp_path):
    publish(store, mac, AUTHOR, T0)
    server = empty(tmp_path / "server")
    r = pull(store, server, working_set=False)
    assert (r.index, r.fetched) == ("fetched", 0) and not server.texts.exists()
    assert pull(store, server).fetched == 2


def test_a_machine_missing_the_working_set_may_not_publish(store, mac, tmp_path):
    for i in range(40):
        (mac.texts / f"sermon{i}.pdf").write_text(f"sermon {i}")
    first = publish(store, mac, AUTHOR, T0)
    server = empty(tmp_path / "server")
    pull(store, server, working_set=False)
    reindex(server)
    with pytest.raises(Refused, match="index only"):                 # its release would have no texts at all
        publish(store, server, AUTHOR, T0, force=True)

    for i in range(30):                                              # most of a shelf lost on the Mac
        (mac.texts / f"sermon{i}.pdf").unlink()
    reindex(mac)
    with pytest.raises(Refused, match=r"30 of the 42 texts and books .* are missing here \(the first: texts/sermon0.pdf"):
        publish(store, mac, AUTHOR, T0 + timedelta(minutes=1))
    assert read_pointer(store)[0].release == first.id
    assert len(publish(store, mac, AUTHOR, T0 + timedelta(minutes=2), force=True).texts) == 11
    (mac.texts / "sermon35.pdf").unlink()                            # dropping a file or two is ordinary
    reindex(mac)
    assert len(publish(store, mac, AUTHOR, T0 + timedelta(minutes=3)).texts) == 10


def test_rollback_to_a_named_release(store, mac, tmp_path):
    first = publish(store, mac, AUTHOR, T0)
    server = empty(tmp_path / "server")
    (mac.books / "new.md").write_text("# New")
    reindex(mac)
    second = publish(store, mac, AUTHOR, T0 + timedelta(minutes=1))
    pull(store, server, working_set=False)
    assert digest(server.index_db).sha256 == second.index.sha256
    assert pull(store, server, to=first.id, working_set=False).was == second.id
    assert digest(server.index_db).sha256 == first.index.sha256 and V.current(server.index_db)
    assert read_pointer(store)[0].release == second.id               # the pointer isn't moved by a pull
    with pytest.raises(NotFound, match="no release nope"):
        pull(store, server, to="nope")
    with pytest.raises(NotFound, match="Nothing has been published"):
        pull(FolderStore(tmp_path / "empty-bucket"), server)


def test_an_earlier_release_can_be_made_live_again(store, mac, tmp_path):
    good = publish(store, mac, AUTHOR, T0)
    dev = empty(tmp_path / "dev")
    pull(store, dev)
    (dev.books / "mistake.md").write_text("# Should never have gone out")
    reindex(dev)
    bad = publish(store, dev, AUTHOR, T0 + timedelta(minutes=1))
    assert make_live(store, good.id, "owner@mac", "later")
    pointer, _ = read_pointer(store)
    assert (pointer.release, pointer.history, pointer.by) == (good.id, (good.id, bad.id), "owner@mac")
    assert not make_live(store, good.id, "owner@mac", "later")       # already live
    server = empty(tmp_path / "server")
    pull(store, server)                                               # a plain pull now gets the good one
    assert digest(server.index_db).sha256 == good.index.sha256 and not (server.books / "mistake.md").exists()
    with pytest.raises(Refused, match=f"built on {bad.id}"):          # dev must pull before publishing again
        reindex(dev)
        publish(store, dev, AUTHOR, T0 + timedelta(minutes=2))
    with pytest.raises(NotFound):
        make_live(store, "nope", "owner@mac", "later")
    with pytest.raises(Refused, match="moved the live release"):
        make_live(Interrupted(store.root, lambda: make_live(store, bad.id, "x", "y")), bad.id, "owner@mac", "later")


class Edited(FolderStore):
    """A store during whose uploads someone edits a file that has already been hashed."""

    def __init__(self, root: Path, victim: Path):
        super().__init__(root)
        self.victim = victim

    def upload(self, key, path, progress=None):
        if path == self.victim:
            path.write_text("edited after it was hashed")
        super().upload(key, path, progress)


def test_a_file_edited_during_the_upload_is_not_left_under_the_wrong_hash(store, mac):
    victim = mac.books / "theology/hodge/vol1.md"
    was = digest(victim)
    with pytest.raises(StError, match=r"1 file\(s\) changed while being published .*vol1.md"):
        publish(Edited(store.root, victim), mac, AUTHOR, T0)
    assert read_pointer(store) == (None, ABSENT) and not list(store.objects("releases/"))
    assert was.key not in {o.key for o in store.objects("blobs/")}  # taken back: a later publish sends it again
    m = publish(store, mac, AUTHOR, T0 + timedelta(minutes=1))
    assert digest(store.root / m.books["theology/hodge/vol1.md"].key).sha256 == digest(victim).sha256


def test_prune_keeps_recent_releases_and_every_file_they_list(store, mac, tmp_path):
    releases = []
    for i in range(4):                                               # three days apart: older than GRACE each time
        (mac.books / f"book{i}.md").write_text(f"# {i}")
        (mac.texts / "rewritten.pdf").write_text(f"version {i}")
        reindex(mac)
        releases.append(publish(store, mac, AUTHOR, T0 + timedelta(days=3 * i), keep=2))
    left = sorted(o.key.split("/")[1] for o in store.objects("releases/"))
    assert left == [releases[2].id, releases[3].id]
    kept = {b.key for m in releases[2:] for b in m.blobs()}
    assert {o.key for o in store.objects("blobs/")} == kept
    assert releases[0].texts["theology/Hodge.pdf"].key in kept       # shared with the first release, still listed
    assert releases[0].index.key not in kept and releases[1].texts["rewritten.pdf"].key not in kept
    server = empty(tmp_path / "server")
    for m in releases[2:]:                                           # both kept releases are whole
        pull(store, server, to=m.id, replace=True)
        assert digest(server.index_db).sha256 == m.index.sha256
    with pytest.raises(NotFound):
        pull(store, server, to=releases[0].id)


def test_prune_leaves_a_publish_under_way_alone(store, mac, tmp_path):
    publish(store, mac, AUTHOR, T0)
    dev = empty(tmp_path / "dev")
    pull(store, dev)
    (dev.books / "half.md").write_text("# Half")
    reindex(dev)
    with pytest.raises(Refused):                                     # dev uploads, then loses the pointer
        publish(Interrupted(store.root, lambda: _republish(store, mac)), dev, AUTHOR, T0)
    live = read_pointer(store)[0]
    (orphan,) = {o.key.split("/")[1] for o in store.objects("releases/")} - set(live.history)
    blobs = {o.key for o in store.objects("blobs/")}
    now = datetime.now(UTC).timestamp()
    assert prune(store, 1, now) == []                                # young: it might still be going live
    assert {o.key for o in store.objects("blobs/")} == blobs
    gone = prune(store, 1, now + GRACE + 60)
    assert orphan in gone and [o.key for o in store.objects("releases/")] == [Manifest.key(live.release)]
    assert pull(store, empty(tmp_path / "server")).index == "fetched"


def _republish(store, lib):
    (lib.books / "another.md").write_text("# Another")
    reindex(lib)
    publish(store, lib, AUTHOR, T0 + timedelta(seconds=1))


def test_a_manifest_cannot_name_files_outside_the_library(store, mac, tmp_path):
    m = publish(store, mac, AUTHOR, T0)
    raw = m.to_dict()
    for bad in ("../../escape.md", "/etc/passwd", "a//b", "a/./b"):
        with pytest.raises(StError, match="names a file it shouldn't"):
            Manifest.from_dict({**raw, "books": {bad: ["0" * 64, 1]}})
    with pytest.raises(StError, match="format this code doesn't read"):
        Manifest.from_dict({**raw, "format": 99})
    assert Manifest.from_dict(json.loads(json.dumps(raw))) == m


def test_folder_store_conditional_writes(store):
    store.write("k", b"one", expect=ABSENT)
    with pytest.raises(Conflict):
        store.write("k", b"two", expect=ABSENT)
    data, version = store.read("k")
    store.write("k", b"two", expect=version)
    with pytest.raises(Conflict):
        store.write("k", b"three", expect=version)
    store.write("k", b"four")
    assert store.read("k")[0] == b"four"
    with pytest.raises(NotFound):
        store.read("missing")
    with pytest.raises(ValueError):
        store.read("../outside")
    store.delete(["k", "never-there"])
    assert list(store.objects("")) == []


class StubS3:
    """The few calls S3Store makes, recorded; `fail` makes the next call raise that error code."""

    def __init__(self):
        self.calls: list[tuple[str, dict]] = []
        self.fail: str | None = None

    def _call(self, name, kwargs):
        self.calls.append((name, kwargs))
        if self.fail:
            code, self.fail = self.fail, None
            raise ClientError({"Error": {"Code": code, "Message": code}}, name)

    def put_object(self, **kw):
        self._call("put_object", kw)

    def get_object(self, **kw):
        self._call("get_object", kw)
        return {"Body": type("Body", (), {"read": lambda self: b"{}"})(), "ETag": '"abc"'}

    def download_file(self, *args, **kw):
        self._call("download_file", {"args": args, **kw})

    def delete_objects(self, **kw):
        self._call("delete_objects", kw)

    def get_paginator(self, name):
        modified = datetime(2026, 12, 1, tzinfo=UTC)
        pages = [{"Contents": [{"Key": "lib/blobs/aa", "Size": 3, "LastModified": modified}]}, {}]
        return type("Paginator", (), {"paginate": lambda self, **kw: pages})()


def test_s3_store_uses_conditional_writes_and_names_its_errors():
    client = StubS3()
    s3 = S3Store("bucket", "/lib/", client)
    assert str(s3) == "s3://bucket/lib/"
    s3.write("current.json", b"{}", expect=ABSENT)
    s3.write("current.json", b"{}", expect='"abc"')
    s3.write("releases/x/manifest.json", b"{}")
    puts = [kw for name, kw in client.calls if name == "put_object"]
    assert [kw["Key"] for kw in puts] == ["lib/current.json", "lib/current.json", "lib/releases/x/manifest.json"]
    assert puts[0]["IfNoneMatch"] == "*" and puts[1]["IfMatch"] == '"abc"'
    assert "IfMatch" not in puts[2] and "IfNoneMatch" not in puts[2]
    for code in ("PreconditionFailed", "ConditionalRequestConflict"):
        client.fail = code
        with pytest.raises(Conflict):
            s3.write("current.json", b"{}", expect='"abc"')
    client.fail = "AccessDenied"
    with pytest.raises(ClientError):
        s3.write("current.json", b"{}")
    assert s3.read("current.json") == (b"{}", '"abc"')
    client.fail = "NoSuchKey"
    with pytest.raises(NotFound):
        s3.read("current.json")
    client.fail = "404"
    with pytest.raises(NotFound):
        s3.download("blobs/aa", Path("/nowhere"))
    assert [(o.key, o.size) for o in s3.objects("blobs/")] == [("blobs/aa", 3)]
    s3.delete([f"blobs/{i}" for i in range(1500)])
    batches = [kw["Delete"]["Objects"] for name, kw in client.calls if name == "delete_objects"]
    assert [len(b) for b in batches] == [1000, 500] and batches[0][0] == {"Key": "lib/blobs/0"}


def test_the_commands(store, mac, tmp_path):
    def run(lib: Library, *args: str, where: str | None = None):
        settings = Settings(data=lib.index_db.parent, texts=lib.texts, socket=tmp_path / "s",
                            library_store=str(store.root) if where is None else where)
        return CliRunner().invoke(app, list(args), obj=settings)

    r = run(mac, "status", where="")
    assert r.exit_code == 1 and "set ST_LIBRARY_STORE" in r.output
    r = run(mac, "status")
    assert "Live release: none yet" in r.output and "built here, from no release" in r.output
    r = run(mac, "publish")
    assert r.exit_code == 0 and "is live" in r.output
    live = read_pointer(store)[0].release
    assert f"built on {live}" in run(mac, "status").output and f"Live release: {live}" in run(mac, "status").output

    server = empty(tmp_path / "server")
    assert "no library" in run(server, "status").output
    r = run(server, "pull", "--index-only")
    assert r.exit_code == 0 and "are now that release's" in r.output and not server.texts.exists()
    reindex(server)
    assert "rebuilt here since, not published" in run(server, "status").output
    r = run(server, "pull", "--index-only")
    assert r.exit_code == 1 and "Error:" in r.output and "--replace" in r.output
    assert run(server, "pull", "--index-only", "--replace").exit_code == 0
    r = run(server, "pull", "--to", "nope")
    assert r.exit_code == 1 and "no release nope" in r.output
    assert isinstance(open_store("s3://bucket/some/prefix"), S3Store)
