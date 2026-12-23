"""The Bibles: verse, commentary (what is written on a passage), cited (where the library cites
it), proofs (a section of the standards' proof texts), harmony (the WCF against Savoy, the 1689
and its 1647 text), xref (the passages most linked to a verse),
intros (on a whole book), bible-search, bibles."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from typing import Optional

import typer

from st import catalog, licence
from st.bible import DEFAULT, DISPLAY, LXX, book_name, lxx_psalm, parse, versions
from st.index import crossrefs
from st.index import query as Q
from st.errors import NotFound
from st.index import harmony as H
from st.index.scripture import omitted, proof_texts
from st.cli.app import _db, _settings, _size, app
from st.index.database import IndexDb


def _versions(v: Optional[str]) -> list[str]:
    ids = [x for x, *_ in versions()]
    if not v:
        return DEFAULT
    if v == "all":
        return ids
    out = [x.strip().lower() for x in v.split(",")]
    bad = [x for x in out if x not in ids]
    if bad:
        raise SystemExit(f"Unknown version(s) {bad}; choose from {', '.join(ids)}")
    return out


@app.command()
def verse(ctx: typer.Context,
          ref: str = typer.Argument(..., help='e.g. "Rom. 5:12-21", "John 3:16, 18", "Ps 23"'),
          version: Optional[str] = typer.Option(None, "--version", "-v",
                                                help="Comma-separated: kjv,asv,bsb,svv,tr,wlc or 'all' "
                                                     "(default kjv,asv,bsb)"),
          max_verses: int = typer.Option(40, "--max-verses", "-m")):
    """Look up a Bible passage in one or more public-domain versions."""
    labels = {v: lab for v, _, lab, _ in versions()}
    try:
        refs = parse(ref)
    except ValueError as e:
        raise SystemExit(str(e))
    db = _db(ctx)
    for r in refs:
        typer.echo(f"**{r}**")
        for v in _versions(version):
            note = ""
            rr = r
            if v in LXX and r.book == "Psalms":
                c1, c2 = lxx_psalm(r.ch1, r.v1), lxx_psalm(r.ch2, r.v2)
                rr = replace(r, ch1=c1, ch2=c2)
                if c1 != r.ch1:
                    note = f" *(LXX Ps {c1}; verse numbers may be offset by the title)*"
            rows = Q.verses(db, rr, v)
            gaps = omitted(db, rr, v)
            left_out = "".join(f"\n  - *The {labels[v]} leaves out {c}:{n} (the earliest manuscripts lack it). "
                               f"KJV: {t}*" for c, n, t in gaps)
            if not rows:
                typer.echo(f"- {labels[v]}: (not in this version)" if not gaps else f"- {labels[v]}:{left_out}")
                continue
            more = len(rows) > max_verses
            rows = rows[:max_verses]
            if len(rows) == 1:
                typer.echo(f"- {labels[v]}{note}: {rows[0]['text']}{left_out}")
            else:
                multi = rows[0]["chapter"] != rows[-1]["chapter"]
                body = " ".join((f"[{x['chapter']}:{x['verse']}] " if multi else f"[{x['verse']}] ") + x["text"]
                                for x in rows)
                typer.echo(f"- {labels[v]}{note}: {body}" + (" … [more verses; use -m]" if more else "") + left_out)
        typer.echo("")


@app.command()
def commentary(ctx: typer.Context,
               ref: str = typer.Argument(..., help='e.g. "Rom 8:28", "Romans 8", "1 Pet 5:7"'),
               sermons: bool = typer.Option(True, "--sermons/--no-sermons", help="Also list sermons on the text"),
               k: int = typer.Option(3, "--k", "-k", help="Most entries per work")):
    """Commentary on a passage: the commentary sections and chapters, and sermons preached on
    that text, whose passage overlaps REF. An exact lookup by reference, not a text search."""
    try:
        refs = parse(ref)
    except ValueError as e:
        raise SystemExit(str(e))
    db = _db(ctx)
    rows = Q.passage_listing(db, refs, ("commentary", "sermon") if sermons else ("commentary",))
    if not rows:
        typer.echo(f"No commentary or sermon in the library is on {ref}. "
                   f"Try `st search \"{ref}\" -c all` for passages that cite it.")
        return
    per: dict[str, int] = {}
    kind = None
    for r in rows:
        if per.get(r["work_id"], 0) >= k:
            continue
        per[r["work_id"]] = per.get(r["work_id"], 0) + 1
        if r["kind"] != kind:
            kind = r["kind"]
            typer.echo(f"\n## {'Commentaries' if kind == 'commentary' else 'Sermons on the text'}")
        typer.echo(f"- `{r['id']}` ({_size(r['words'])}) — {r['cite']} · on {r['span']}")
    hidden = len(rows) - sum(per.values())
    if hidden:
        typer.echo(f"\n[{hidden} more; use -k to show more per work]")


@app.command()
def cited(ctx: typer.Context,
          ref: str = typer.Argument(..., help='e.g. "Rom 8:28", "John 3:16-18", "Romans 8"'),
          category: str = typer.Option("all", "--category", "-c", help="Shelves, comma-separated (e.g. standards,commentaries), or 'all'"),
          kind: str = typer.Option("all", "--kind", help="proof (the standards' proof texts), text (references in prose), or all"),
          k: int = typer.Option(3, "--k", "-k", help="Most places per work")):
    """Where the library cites a passage: the standards' proof texts (with the words each is attached
    to) and every reference to it in the works' prose, by work. Only references that name verses
    count; a whole chapter (\"Romans 8\") finds any verse in it. An exact lookup, not a text search."""
    if kind not in ("proof", "text", "all"):
        raise SystemExit("--kind is proof, text or all")
    try:
        refs = parse(ref)
    except ValueError as e:
        raise SystemExit(str(e))
    cats = None if category == "all" else [c.strip() for c in category.split(",")]
    try:
        works = Q.cited_listing(_db(ctx), refs, ("proof", "text") if kind == "all" else (kind,), cats, k)
    except sqlite3.OperationalError:
        raise SystemExit("This index was built before the citation index. Run: st index")
    if not works:
        typer.echo(f"Nothing in the library cites {ref}. Try `st commentary \"{ref}\"` for commentary on it.")
        return
    places = sum(len(w["nodes"]) + w["more"] for w in works)
    typer.echo(f"# {'; '.join(map(str, refs))}: cited in {places:,} place{'s' if places != 1 else ''} "
               f"in {len(works)} work{'s' if len(works) != 1 else ''}")
    shelf = None
    for w in works:
        if w["category"] != shelf:
            shelf = w["category"]
            typer.echo(f"\n## {catalog.category_name(shelf)}")
        by = f"{w['author']}, " if w["author"] else ""
        typer.echo(f"\n### {by}{w['work']} (`{w['work_id']}`): {len(w['nodes']) + w['more']}")
        for n in w["nodes"]:
            how = f"proof {n['marker']}" if n["kind"] == "proof" else f"{n['times']}×" if n["times"] > 1 else ""
            note = ", ".join(x for x in (n["span"], how, f"cites {n['cites']} verse{'s' if n['cites'] != 1 else ''}") if x)
            typer.echo(f"- `{n['id']}` ({note}) — {n['cite']}: “{n['words']}”")
        if w["more"]:
            typer.echo(f"  [{w['more']} more; use -k]")


@app.command()
def proofs(ctx: typer.Context,
           node: str = typer.Argument(..., help="A section of the standards, e.g. wcf.1.1, wsc.q1, or a chapter: wcf.28"),
           version: str = typer.Option("kjv", "--version", "-v", help="The Bible the verses are given in"),
           text: bool = typer.Option(True, "--text/--refs-only", help="Give the verses' text, or only the references")):
    """A section of the confessions or catechisms with its proof texts: each footnote, the words it is
    attached to, and the verses it gives. For a chapter, every section in it."""
    db = _db(ctx)
    try:
        found = proof_texts(db, node, version.lower())
    except (NotFound, ValueError) as e:
        raise SystemExit(str(e))
    except sqlite3.OperationalError:
        raise SystemExit("This index was built before the citation index. Run: st index")
    if not found:
        typer.echo(f"{Q.cite(db, node)} has no proof texts in the library.")
        return
    label = {v: lab for v, _, lab, _ in versions()}[version.lower()]
    typer.echo(f"# {Q.cite(db, node)}: proof texts" + (f" ({label})" if text else ""))
    section = None
    for f in found:
        if f["node_id"] != section and f["node_id"] != node:
            typer.echo(f"\n## {Q.cite(db, f['node_id'])} (`{f['node_id']}`)")
        section = f["node_id"]
        typer.echo(f"\n[{f['marker']}] “{f['clause']}”")
        for r in f["refs"]:
            if not text:
                typer.echo(f"- {r['ref']}")
                continue
            multi = len({v["chapter"] for v in r["verses"]}) > 1
            body = " ".join((f"[{v['chapter']}:{v['verse']}] " if multi else f"[{v['verse']}] ") + v["text"]
                            + (" *(from the KJV: this Bible leaves it out)*" if v["omitted"] else "")
                            for v in r["verses"])
            more = f" … [{r['more']} more verses]" if r["more"] else ""
            typer.echo(f"- {r['ref']}: {body or '(not in this Bible)'}{more}")


@app.command()
def harmony(ctx: typer.Context,
            node: Optional[str] = typer.Argument(None, help="A section or chapter: wcf.28.1, wcf.28, wsc.q1, savoy.21.1; "
                                                         "none: where the confessions differ, chapter by chapter"),
            with_: str = typer.Option("all", "--with", "-w", help="wcf1647, savoy, lbcf (or wcf, from the others), "
                                                                 "comma-separated, or all"),
            spelling: bool = typer.Option(False, "--spelling", help="Show differences of spelling and punctuation too")):
    """The Westminster Confession and Catechisms word by word against the Savoy Declaration (1658),
    the 1689 Baptist Confession and the 1647 text ([-only in NODE-]{+only in the other+}), each
    labelled Identical, Wording only, Changed, or Not in …. Quote these differences exactly."""
    s = _settings(ctx)
    db = IndexDb(s.index_db).connect(licence.comparable(s.hidden))     # the 1647 text too
    want = None if with_ == "all" else [w.strip() for w in with_.split(",")]
    try:
        if node is None:
            _harmony_overview(db)
            return
        node = H.resolve(db, node)
        c = H.compare(db, node, want, spelling)
    except KeyError:
        raise SystemExit(f"{node} isn't in the confession harmony: it compares the WCF, WLC and WSC "
                         "with the 1647 text, the WCF with Savoy and the 1689.")
    except sqlite3.OperationalError:
        raise SystemExit("This index was built before the confession harmony. Run: st index")
    if want and not any(o["work"] in want for o in c["options"]):
        raise SystemExit(f"--with is {', '.join(o['work'] for o in c['options'])} or all, here")
    if "sections" in c:
        _harmony_chapter(db, node, c, want)
    else:
        _harmony_section(db, node, c)


def _harmony_chapter(db, node: str, c: dict, want: list[str] | None):
    cols = [o for o in c["options"] if not want or o["work"] in want]
    typer.echo(f"# {Q.cite(db, node)} compared: " + " · ".join(o["label"] for o in cols))
    for sec in c["sections"]:
        row = sec["added"] or " · ".join(sec["kinds"][o["work"]] for o in cols)
        typer.echo(f"- {Q.cite(db, sec['id'])} (`{sec['id']}`): {row}")


def _harmony_section(db, node: str, c: dict):
    typer.echo(f"# {Q.cite(db, node)} compared")
    if c.get("added"):
        typer.echo(f"\n{c['added']}: no Westminster section corresponds.")
    if c.get("note"):
        typer.echo(f"\n*Note:* {c['note']}")
    for x in c["comparisons"]:
        if x["id"] is None:
            typer.echo(f"\n## {x['label']}: {x['kind_label']}")
            continue
        typer.echo(f"\n## {x['label']}, {Q.cite(db, x['id'])} (`{x['id']}`): {x['kind_label']}")
        if x["kind"] != "same":
            typer.echo(H.text_diff(x["runs"]))


def _harmony_overview(db):
    o = H.overview(db)
    typer.echo(f"# Where the confessions differ (from the WCF's {'American' if o['base'] == 'wcf' else '1647'} text)")
    for ch in o["chapters"]:
        parts = []
        for w, n in ch["counts"].items():
            bits = [f"{n['changed']} changed" if n["changed"] else "", f"{n['missing']} not there" if n["missing"] else ""]
            parts.append(f"{o['works'].get(w, w)}: {', '.join(b for b in bits if b)}")
        typer.echo(f"\n## {ch['heading']} (`{ch['id']}`, {ch['sections']} sections)")
        typer.echo("; ".join(parts))
        for n in ch["notes"]:
            typer.echo(f"- *Note* ({Q.cite(db, n['id'])}): {n['note']}")
    if o["added"]:
        typer.echo("\n## Sections with no Westminster counterpart")
        for a in o["added"]:
            typer.echo(f"- {a['label']}, {a['heading']}: {', '.join(a['ids'])}")


@app.command()
def intros(ctx: typer.Context,
           book: str = typer.Argument(..., help='A book of the Bible, e.g. "Romans", "1 Cor", "Psalms"')):
    """The library's introductions to a book of the Bible: the commentators' prefaces, Arguments
    and Introductions to it, the Bible dictionaries' entries on it, and JFB's sections of it."""
    name = book_name(book)
    if not name:
        raise SystemExit(f"Not a book of the Bible: {book!r}")
    found = Q.book_introductions(_db(ctx), name)
    typer.echo(f"# Introductions to {DISPLAY[name] if name != 'Psalms' else name}")
    for key, label in (("intros", "Commentaries"), ("dictionary", "Bible dictionaries")):
        typer.echo(f"\n## {label}")
        for r in found[key]:
            typer.echo(f"- `{r['id']}` ({_size(r['words'])}) — {r['cite']}")
        if not found[key]:
            typer.echo("(none in the library)")
    if found["sections"]:
        typer.echo(f"\n## JFB's sections ({len(found['sections'])})")
        for span, title in found["sections"]:
            typer.echo(f"- {span} · {title}")


@app.command("bible-search")
def bible_search(ctx: typer.Context,
                 query: str,
                 version: Optional[str] = typer.Option("kjv", "--version", "-v",
                                                       help="Comma-separated versions, or 'all'"),
                 k: int = typer.Option(10, "--k", "-k")):
    """Find verses by their words, e.g. to identify a quotation an author gives without a reference."""
    labels = {v: lab for v, _, lab, _ in versions()}
    rows = Q.bible_search(_db(ctx), query, _versions(version), k)
    if not rows:
        typer.echo("No matches.")
    for r in rows:
        typer.echo(f"- {DISPLAY[r['book']]} {r['chapter']}:{r['verse']} ({labels[r['version']]}): {r['text']}")


@app.command()
def bibles():
    """List the Bible versions available to `st verse`."""
    for v, _, lab, note in versions():
        typer.echo(f"- **{v}** — {lab}{' (default)' if v in DEFAULT else ''}: {note}")


@app.command()
def xref(ctx: typer.Context,
         ref: str = typer.Argument(..., help='A verse or verses, e.g. "John 1:1", "Rom 8:28-30"'),
         k: int = typer.Option(10, "--k", "-k", help="How many to list"),
         version: str = typer.Option("kjv", "--version", "-v", help="The Bible to quote: kjv, bsb, …")):
    """The passages most often linked to a verse (OpenBible.info's cross-references, mostly the
    Treasury of Scripture Knowledge), ranked by readers' votes, each quoted. Several verses: their
    links merged, votes added up. Marked where a Westminster standard gives both as proof texts
    under one footnote. A suggestion to read and judge, not an argument."""
    db = _db(ctx)
    if version not in {x for x, *_ in versions()}:
        raise SystemExit(f"Unknown version {version!r}")
    try:
        refs = parse(ref)
        rows = crossrefs.of(db, refs)
    except ValueError as e:
        raise SystemExit(str(e))
    if not rows:
        typer.echo(f"No cross-references for {ref}.")
        return
    typer.echo(f"Cross-references for {'; '.join(str(r) for r in refs)}, by readers' votes (from OpenBible.info):")
    for r in rows[:k]:
        text, n = crossrefs.quoted(db, (r["book_ord"], r["start"], r["stop"]), version, most=3)
        text = text if len(text) <= 160 else text[:157].rsplit(" ", 1)[0] + " …"
        notes = [f"{r['votes']} {'vote' if r['votes'] == 1 else 'votes'}"]
        if r["reverse"]:
            notes.append("linked the other way")
        if len(refs) > 1 or len(r["from"]) > 1 or r["from"][0] != str(refs[0]):
            notes.append("from " + ", ".join(r["from"]))
        line = f"- **{r['ref']}** ({'; '.join(notes)}): {text or '(not in this Bible)'}"
        if r["proof"]:
            line += " *Also proof texts together: " + ", ".join(f"{p['cite']} [^{p['marker']}]" for p in r["proof"]) + "*"
        typer.echo(line)
    if len(rows) > k:
        typer.echo(f"\n[{len(rows) - k} more; use -k to show more]")
