"""The places and people the Bible names: places, place, people, person."""

from __future__ import annotations


import typer

from st.bible import parse
from st.index import people as people_index
from st.index import places as place_index
from st.cli.app import _db, app


def _where(p: dict) -> str:
    if p["lon"] is None:
        return "not located"
    c = place_index.certainty(p["score"])
    site = f" at {p['site']}" if p["site"] and p["site"] != p["name"] else ""
    return f"{c}{site} ({p['lat']:.3f}, {p['lon']:.3f})"


@app.command()
def places(ctx: typer.Context, ref: str = typer.Argument(..., help='e.g. "Isaiah 10", "Acts 16:6-12"')):
    """Places named in a passage, with where each is thought to be and how certain that is
    (OpenBible.info). Use the IDs with `st place`, or in a ```map block in an answer."""
    try:
        refs = parse(ref)
    except ValueError as e:
        raise SystemExit(str(e))
    rows = place_index.for_refs(_db(ctx), refs)
    if not rows:
        typer.echo(f"No places are named in {ref}.")
        return
    for p in rows:
        vs = ", ".join(f"{c}:{v}" for c, v in p["here"][:6]) + (" …" if len(p["here"]) > 6 else "")
        typer.echo(f"- `{p['id']}` {p['name']} ({p['kind']}) — {_where(p)} · v. {vs}")
    typer.echo(f"\n{place_index.CREDIT}")


@app.command()
def place(ctx: typer.Context, name: str = typer.Argument(..., help="A place ID from `st places`, or a name: 'Bethel'")):
    """One place: where it is thought to be, the other proposals, the verses that name it and
    its entries in the Bible dictionaries."""
    db = _db(ctx)
    p = place_index.get(db, name)
    if not p:
        found = place_index.search(db, name)
        if len(found) != 1 and not (found and found[0]["name"].lower() == name.lower()
                                    and (len(found) == 1 or found[1]["name"].lower() != name.lower())):
            if not found:
                raise SystemExit(f"No place called {name!r}.")
            typer.echo(f"Several places match {name!r}:")
            for f in found:
                typer.echo(f"- `{f['id']}` {f['name']} ({f['kind']}, {f['verses']} verses) — {_where(f)}")
            return
        p = place_index.get(db, found[0]["id"])
    assert p is not None
    typer.echo(f"# {p['name']} (`{p['id']}`, {p['kind']})\n")
    typer.echo(f"Location: {_where(p)}" + (f", to about {p['precision_m']:,} m" if p["precision_m"] else ""))
    for a in p["alternatives"]:
        typer.echo(f"- also proposed: {a['site']} ({place_index.certainty(a['score'])}; {a['lat']:.3f}, {a['lon']:.3f})")
    refs = [place_index.ref_text(*r) for r in p["refs"]]
    typer.echo(f"\nNamed in {len(refs)} verse{'s' if len(refs) != 1 else ''}: " + "; ".join(refs[:40])
               + (f"; … ({len(refs) - 40} more)" if len(refs) > 40 else ""))
    if p["dictionary"]:
        typer.echo("\nDictionary entries: " + ", ".join(f"`{d['id']}`" for d in p["dictionary"]))
    typer.echo(f"\n{place_index.CREDIT}")


def _who(p: dict) -> str:
    aka = [a.strip() for a in p["aka"].split(",") if a.strip()][:4]
    return f"`{p['id']}` {p['title']}" + (f" (also {', '.join(aka)})" if aka else "") + f", {p['verses']} verses"


@app.command()
def people(ctx: typer.Context, ref: str = typer.Argument(..., help='e.g. "Genesis 25", "Matt 1:1-16"')):
    """People named in a passage (Theographic). Use the IDs with `st person`, or in a ```family
    block in an answer."""
    try:
        refs = parse(ref)
    except ValueError as e:
        raise SystemExit(str(e))
    rows = people_index.in_passage(_db(ctx), refs)
    if not rows:
        typer.echo(f"No people are named in {ref}.")
        return
    for p in rows:
        vs = ", ".join(f"{c}:{v}" for c, v in p["here"][:6]) + (" …" if len(p["here"]) > 6 else "")
        typer.echo(f"- {_who(p)} · v. {vs}")
    typer.echo(f"\n{people_index.CREDIT}")


@app.command()
def person(ctx: typer.Context, name: str = typer.Argument(..., help="A person ID from `st people`, or a name: 'Abraham'")):
    """One person and their family: parents, spouses, children (by their mother or father),
    siblings full and half, each link with the verses for it and any note on a disputed reading."""
    db = _db(ctx)
    p = people_index.get(db, name)
    if not p:
        want = name.strip().lower()
        found = [x for x in people_index.search(db, name, 20) if want in people_index.names_of(x)] or people_index.search(db, name)
        found.sort(key=lambda x: -x["verses"])
        if not found:
            raise SystemExit(f"No person called {name!r}.")
        if len(found) > 1:
            typer.echo(f"Several people match {name!r} (most named first):")
            for f in found:
                typer.echo(f"- {_who(f)}")
            return
        p = found[0]
    fam = people_index.family(db, p["id"])
    assert fam is not None
    f = fam
    typer.echo(f"# {_who(f)}\n")

    def line(r: dict, extra: str = "") -> str:
        ev = r["link"]
        refs = "; ".join(ev["refs"][:4])
        src = (f" — {refs}" if ev["given"] else f" — both named in {refs}") if refs else ""
        return f"- `{r['id']}` {r['title']}{extra}{src}" + (f"\n  Note: {ev['note']}" if ev["note"] else "")

    for key, label in (("parents", "Parents"), ("spouses", "Spouses")):
        if f[key]:
            typer.echo(f"{label}:\n" + "\n".join(line(r) for r in f[key]))
    if f["children"]:
        typer.echo("Children:\n" + "\n".join(
            line(r, f" (by {f['names'][r['with']]})" if r["with"] else "") for r in f["children"]))
    if f["siblings"]:
        kind = {True: " (half)", False: " (full)", None: ""}
        typer.echo("Siblings:\n" + "\n".join(
            line(r, kind[r["half"]] + (f" (through {', '.join(f['names'][v] for v in r['via'])})"
                                       if r["via"] and not r["link"]["refs"] else ""))
            for r in f["siblings"]))
    typer.echo(f"\n{people_index.CREDIT}")
