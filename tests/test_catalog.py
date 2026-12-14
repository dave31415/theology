"""The catalog: licences (st.licence: where a work's text may be sent) and the shelves."""

from __future__ import annotations

import pytest

from st import catalog, licence


def test_a_work_goes_only_where_its_licence_says(monkeypatch):
    """A copyrighted work the owner supplied would go to the answering model and not the judges.
    The library holds none now, so this one is made up."""
    mine = catalog.Entry(id="mine", kind="work", display="Mine",
                         licence={"status": "copyrighted", "serve_to_others": False, "send_to": ["answering_model"]})
    monkeypatch.setattr(catalog, "entries", lambda: {"mine": mine})
    assert licence.may_send("mine", "answering_model") and not licence.may_send("mine", "judges")
    assert not licence.may_serve("mine") and "mine" in licence.hidden(owner=False)


def test_public_domain_works_go_everywhere():
    assert all(licence.may_send("hodge", d) for d in licence.DESTINATIONS)


def test_unknown_work_or_destination():
    assert not licence.may_send("no_such_work", "answering_model")
    with pytest.raises(ValueError):
        licence.may_send("hodge", "anywhere")


def test_every_catalog_licence_is_complete():
    bad = {e.id: licence.problems(e) for e in [*catalog.entries().values(), *catalog.bibles()]
           if licence.problems(e)}
    assert bad == {}


def test_problems():
    e = catalog.Entry(id="x", kind="work", display="X", licence={"send_to": ["judges", "everyone"]})
    assert licence.problems(e) == ["no licence status", "unknown send_to destination 'everyone'"]


def test_shelves_cover_every_category_in_the_catalog():
    cats = set(catalog.category_order())
    assert {e.category for e in catalog.entries().values()} <= cats
    assert catalog.category_name("standards/church_order") == "Church order (historical)"
    assert [s.id for s in catalog.shelves()][:2] == ["standards", "theology"]


def test_who_sees_what():
    friend, owner = licence.hidden(owner=False), licence.hidden(owner=True)
    assert friend == {"wcf", "wsc", "wlc"}                                  # the only works kept to the owner
    assert not {"wcf1647", "wsc1647", "wlc1647", "hodge"} & friend         # the 1647 texts stand in
    assert owner == {"wcf1647", "wsc1647", "wlc1647"}                       # the owner sees the PCA text
    assert not licence.may_serve("wcf") and licence.may_serve("hodge")
