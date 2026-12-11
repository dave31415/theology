"""The Bibles: verse, commentary (what is written on a passage), bible-search, bibles, cited (where
the library cites a passage), proofs (a standard's proof texts), harmony (a standard beside its 1647
text, Savoy and the 1689), xref (the passages most linked to a verse)."""

from __future__ import annotations

from dataclasses import replace
from typing import Optional

import typer

from st.bible import DEFAULT, DISPLAY, LXX, lxx_psalm, parse, versions
from st.index import citations, crossrefs, harmony
from st.index import query as Q
from st.index.scripture import omitted
from st.cli.app import _db, _size, app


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
def cited(ctx: typer.Context,
          ref: str = typer.Argument(..., help='e.g. "Rom 8:28", "John 3:16-18"'),
          kind: Optional[str] = typer.Option(None, "--kind", help="proof (the standards' proof texts) or "
                                                                  "text (references in prose); default both"),
          category: Optional[str] = typer.Option(None, "--category", "-c",
                                                 help="Comma-separated shelves, e.g. theology,standards"),
          k: int = typer.Option(3, "--k", "-k", help="Most entries per work")):
    """Where the library cites a passage: the standards that give it as a proof text (with the
    words it proves), then every section that cites it in its text (with the sentence), grouped by
    work. An exact lookup by reference (st.index.citations); whole chapters aren't indexed."""
    try:
        refs = parse(ref)
        rows = citations.cited(_db(ctx), refs, kind, [c.strip() for c in category.split(",")] if category else None)
    except ValueError as e:
        raise SystemExit(str(e))
    if not rows:
        typer.echo(f"Nothing in the library cites {ref}" + (f" as a {kind} reference." if kind else "."))
        return
    per: dict[str, int] = {}
    more = 0
    heading = None
    for r in rows:
        if per.get(r["work_id"], 0) >= k:
            more += 1
            continue
        per[r["work_id"]] = per.get(r["work_id"], 0) + 1
        if r["group"] != heading:
            heading = r["group"]
            typer.echo(f"\n## {heading}")
        cites = ", ".join(r["refs"])
        if r["kind"] == "proof":
            typer.echo(f"- `{r['node_id']}` {r['cite']} [^{r['marker']}] ({cites}): “{r['clause']}”")
        else:
            typer.echo(f"- `{r['node_id']}` {r['cite']} ({cites}; {r['node_refs']} {'ref' if r['node_refs'] == 1 else 'refs'} in all): {r['excerpt']}")
    if more:
        typer.echo(f"\n[{more} more; use -k to show more per work]")


@app.command()
def proofs(ctx: typer.Context,
           node: str = typer.Argument(..., help="A standard's section or question, e.g. wcf.1.1, wsc.q1"),
           version: str = typer.Option("kjv", "--version", "-v", help="The Bible to quote: kjv, bsb, …"),
           max_verses: int = typer.Option(12, "--max-verses", "-m", help="Most verses quoted per reference")):
    """The proof texts of a confession's section or a catechism's question (and of those under it),
    footnote by footnote, with the words each one proves and its verses quoted."""
    db = _db(ctx)
    if version not in {x for x, *_ in versions()}:
        raise SystemExit(f"Unknown version {version!r}")
    Q.get(db, node)
    notes = citations.node_footnotes(db, node)
    if not notes:
        typer.echo(f"{node} has no proof texts.")
        return
    labels = {v: lab for v, _, lab, _ in versions()}
    current = None
    for nid, f in notes:
        if nid != current:
            current = nid
            typer.echo(f"\n## {Q.cite(db, nid)} (`{nid}`)")
        typer.echo(f"\n[^{f.marker}] “{f.clause}”" if f.marked else f"\n[^{f.marker}] (the whole section)")
        typer.echo(f"Proof texts: {f.text}")
        for r in f.refs:
            rows = Q.verses(db, r, version)
            gaps = omitted(db, r, version)
            if not rows and not gaps:
                typer.echo(f"- **{r}**: (not in the {labels[version]})")
                continue
            shown = rows[:max_verses]
            multi = r.ch1 != r.ch2
            body = " ".join((f"[{x['chapter']}:{x['verse']}] " if multi else f"[{x['verse']}] ") + x["text"]
                            for x in shown)
            cut = f" … [{len(rows) - max_verses} more verses]" if len(rows) > max_verses else ""
            left = "".join(f" *(The {labels[version]} leaves out {c}:{n}. KJV: {t})*" for c, n, t in gaps)
            typer.echo(f"- **{r}**: {body}{cut}{left}")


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


@app.command("harmony")
def harmony_(ctx: typer.Context,
             node: Optional[str] = typer.Argument(None, help="A section or question: wcf.1.1, savoy.20.1, wsc.q1"),
             with_: str = typer.Option("all", "--with", "-w", help="all, savoy, lbcf (or 1689) or 1647"),
             spelling: bool = typer.Option(False, "--spelling", help="Show differences of spelling and punctuation too"),
             propose: bool = typer.Option(False, "--propose", help="Propose the pairs for data/harmony.yaml afresh "
                                                                    "(to check by hand)")):
    """A section of the Westminster Confession (or a catechism question) beside its 1647 text, the
    Savoy Declaration and the 1689 Baptist Confession, word by word: [-only in the first-],
    {+only in the other+}. Spelling and punctuation are ignored unless --spelling."""
    db = _db(ctx)
    if propose:
        harmony.write_proposal(db)
        return
    if not node:
        raise SystemExit("Give a section or question, e.g. st harmony wcf.1.1")
    if with_ not in harmony.WITH:
        raise SystemExit(f"Unknown --with {with_!r}; choose from {', '.join(harmony.WITH)}")
    Q.get(db, node)
    got = harmony.compare(db, node, with_, spelling)
    if got is None:
        typer.echo(f"{node} isn't in the harmony (the Westminster Confession and Catechisms, their 1647 "
                   "text, Savoy and the 1689).")
        return
    base = got["base"]
    typer.echo(f"# {base['cite']} (`{base['node_id']}`)" + (f": {base['label']}" if base["label"] else ""))
    typer.echo(f"\n{base['text']}")
    for o in got["others"]:
        name = o["name"][0].upper() + o["name"][1:]
        if not o["node_id"]:
            typer.echo(f"\n## {name}: {o['label']}")
            continue
        typer.echo(f"\n## {name}: {o['cite']} (`{o['node_id']}`): {o['label']}")
        if o["label"] != "Identical":
            typer.echo(f"\n{harmony.as_text(o['runs']).strip()}")
    for n in got["notes"]:
        typer.echo(f"\nNote ({n['name']}): {n['note']}")
    near = [f"previous `{got['prev']}`" if got["prev"] else "", f"next `{got['next']}`" if got["next"] else ""]
    if any(near):
        typer.echo(f"\n[{'; '.join(x for x in near if x)}]")
