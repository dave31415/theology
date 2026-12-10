"""st — command-line tools over the systematic theology library.

Output is plain Markdown so that both people and Claude can read it.

Whoever runs `app` gives it the process's settings: app(obj=st.settings.load()). The commands
read them from the Typer context (_settings, _db) and pass on what the library needs.
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

import typer
from typer.core import TyperGroup

from st import catalog, conversation, jev, licence, topic_cache
from st import rerank as R
from st import topics as T
from st.bible import DEFAULT, DISPLAY, LXX, lxx_psalm, parse, versions
from st.errors import StError
from st.fetch import _sha
from st.fetch import fetch as fetch_texts
from st.index import people as people_index
from st.index import places as place_index
from st.index import query as Q
from st.index import vectors as V
from st.index.build import build
from st.index.scripture import omitted
from st.ingest.run import ingest as ingest_works
from st.ingest.run import registry
from st.paths import ROOT
from st.render import node_markdown, size
from st.rerank import rerank_hits
from st.server import serve
from st.settings import Settings
from st.settings import load as load_settings


class _Group(TyperGroup):
    """Library errors (st.errors) are printed as "Error: …" with exit status 1, not a traceback."""

    def invoke(self, ctx):
        try:
            return super().invoke(ctx)
        except StError as e:
            typer.echo(f"Error: {e}", err=True)
            raise typer.Exit(1) from e


app = typer.Typer(cls=_Group, add_completion=False, no_args_is_help=True,
                  help="Search, browse and read the systematic theology library.")


_size = size


def _settings(ctx: typer.Context) -> Settings:
    """The settings this run of `app` was given."""
    if not isinstance(ctx.obj, Settings):
        raise RuntimeError("the st commands need their settings: app(obj=st.settings.load())")
    return ctx.obj


def _db(ctx: typer.Context) -> Q.Connection:
    """The index, without the works this reader may not see."""
    s = _settings(ctx)
    return Q.connect(s.index_db, s.hidden)


def _judge(ctx: typer.Context) -> R.Judge:
    """Jev, asked with this run's key, remembering its answers beside this index."""
    s = _settings(ctx)
    return R.Judge(jev.credentials(s), s.index_db)


@app.command()
def fetch(force: bool = typer.Option(False, "--force", help="Download again even if present")):
    """Download the source texts listed in catalog.yaml into texts/ (checksums verified)."""
    for line in fetch_texts(force):
        typer.echo(line)


@app.command()
def ingest(ctx: typer.Context, works: list[str] = typer.Argument(None, help="Work IDs (default: all)")):
    """Extract works from texts/<category>/ into data/books/<category>/ (applies data/corrections.yaml)."""
    s = _settings(ctx)
    for line in ingest_works(s.texts, s.books_dir, works or None):
        typer.echo(line)


@app.command()
def index(ctx: typer.Context, vectors: bool = typer.Option(True, "--vectors/--no-vectors",
                                       help="Also update the local embedding vectors for hybrid search")):
    """Rebuild data/theology.db from data/books/, then the vectors (only changed chunks are re-embedded)."""
    settings = _settings(ctx)
    for wid, s in build(settings.index_db, settings.books_dir, settings.texts).items():
        if wid == "bibles":
            typer.echo(f"bibles: {s['verses']:,} verses")
        elif wid == "passages":
            typer.echo(f"passages: {s['rows']:,} commentary sections and sermons indexed by passage")
        elif wid == "places":
            typer.echo(f"places: {s['rows']:,} places in the Bible" if s["rows"] else
                       "places: none (st fetch downloads them)")
        elif wid == "people":
            typer.echo(f"people: {s['rows']:,} people in the Bible" if s["rows"] else
                       "people: none (st fetch downloads them)")
        else:
            typer.echo(f"{wid}: {s['nodes']} nodes, {s['chunks']} chunks, {s['words']:,} words")
    if vectors:
        s = V.build(settings.index_db)
        typer.echo(f"vectors: {s['chunks']:,} chunks, {s['embedded']:,} embedded ({s['seconds']}s)")


@app.command("catalog")
def catalog_cmd(ctx: typer.Context, check: bool = typer.Option(False, "--check", help="Verify the catalog against the importers and files")):  # noqa: C901
    """The works and Bibles in catalog.yaml: display name, licence, files. --check finds problems."""
    if not check:
        for e in [*catalog.entries().values(), *catalog.bibles()]:
            lic = e.licence.get("status", "?") + ("" if "judges" in (e.licence.get("send_to") or []) else ", no judges")
            typer.echo(f"- **{e.id}** ({e.kind}) — {e.display} [{lic}]")
        return
    problems = []
    reg = registry(_settings(ctx).texts)
    for wid in reg:
        if wid not in catalog.entries():
            problems.append(f"{wid}: in the importer registry but not in catalog.yaml")
    for wid, e in catalog.entries().items():
        if wid not in reg:
            problems.append(f"{wid}: in catalog.yaml but no importer")
        if not e.display:
            problems.append(f"{wid}: missing display name")
        if e.category and e.category not in catalog.category_order():
            problems.append(f"{wid}: category {e.category!r} is on no shelf (catalog.yaml shelves:)")
    for e in [*catalog.entries().values(), *catalog.bibles()]:
        problems += [f"{e.id}: {p}" for p in licence.problems(e)]
    texts = _settings(ctx).texts
    for f in catalog.all_files():
        if not f.under(texts).exists():
            problems.append(f"missing file: texts/{f.path}" + (" (user-supplied)" if f.user_supplied else ""))
        elif f.sha256 and _sha(f.under(texts).read_bytes()) != f.sha256:
            problems.append(f"checksum differs: texts/{f.path}")
    for e, c in catalog.collections():
        missing = sum(1 for n in c["files"] if not (texts / c["dir"] / n).exists())
        if missing:
            problems.append(f"{e.id}: {missing} of {len(c['files'])} collection files missing")
    typer.echo("\n".join(problems) or f"catalog OK: {len(catalog.entries())} works, {len(catalog.bibles())} Bibles, "
                                       f"{len(catalog.all_files())} files")
    if problems:
        raise typer.Exit(1)


@app.command()
def topic(ctx: typer.Context,
          name: Optional[str] = typer.Argument(None, help="Topic ID or name (omit to list the topics)"),
          works: Optional[str] = typer.Option(None, "--works", "-w", help="Comma-separated work IDs"),
          category: str = typer.Option("all", "--category", "-c", help="Shelves, comma-separated, or 'all'"),
          tag: Optional[str] = typer.Option(None, "--tag", "-t"),
          k: int = typer.Option(3, "--k", "-k", help="Passages per work"),
          threshold: float = typer.Option(0.5, "--threshold", help="Least Jev probability to list a passage")):
    """Each work's passages on a topic from the topic map (data/loci.yaml), judged by Jev.

    Finds candidates with the topic's definition and its synonyms (the books' own words, old and
    new), then keeps those Jev judges to treat the subject itself. Without a name, lists the topics."""
    loci, all_topics = T.load()
    if not name:
        for locus in loci:
            typer.echo(f"\n## {locus['name']}")
            for t in locus["topics"]:
                typer.echo(f"- **{t['id']}**: {t['name']}")
        return
    t = T.lookup(name)
    settings = _settings(ctx)
    if not V.available(settings.index_db):
        typer.echo("**`st topic` needs the vectors, which are out of date:** run `uv run st index`.")
        raise typer.Exit(1)
    # The agent often runs the same topic again to see more of it (| sed -n 70,200p), and working
    # one out takes seconds: a finished result is kept, and a repeat is served from it.
    kept = topic_cache.folder(settings.data)
    key = topic_cache.key(settings.index_db, t.id, works, category, tag, k, threshold, settings.hidden)
    if (saved := topic_cache.get(kept, key)) is not None:
        typer.echo(saved, nl=False)
        return
    out: list[str] = []
    complete = _topic_text(_db(ctx), _judge(ctx), t, works, category, tag, k, threshold, out)
    text = "".join(out)
    typer.echo(text, nl=False)
    topic_cache.put(kept, key, text, complete)


def _topic_text(db: Q.Connection, judge: R.Judge, t, works, category, tag, k, threshold,
                out: list[str]) -> bool:
    """`st topic`'s output, into `out`; False if it is incomplete (failed Jev judgments: it is
    kept only briefly)."""
    def echo(s: str = "") -> None:
        out.append(s + "\n")
    cats = None if category == "all" else category.split(",")
    pairs, failed = T.find(db, judge, t, works.split(",") if works else None, cats, tag.split(",") if tag else None,
                           k=k, threshold=threshold)
    echo(f"# {t.name}\n\n{t.definition}\n")
    if failed:
        echo(f"**Note: {failed} Jev judgments failed**; those candidates are left out.\n")
    if not pairs:
        echo("No passage reaches the threshold. Try `st search` with other words.")
        return not failed
    cat_of = {w["id"]: w["category"] for w in Q.works(db)}
    rank = {c: i for i, c in enumerate(catalog.category_order())}
    shelves: dict[str, list] = {}
    for h, p in pairs:
        shelves.setdefault(cat_of.get(h.work_id, "?"), []).append((h, p))
    for cat in sorted(shelves, key=lambda c: rank.get(c, len(rank))):
        echo(f"## {cat}")
        for h, p in shelves[cat]:
            mark = f"jev {p:.2f}" if p is not None else "not judged (kept local)"
            echo(f"- `{h.node_id}` ({h.level}, {_size(h.words)}) — {h.cite} · {mark}")
            echo(f"  {h.path}")
        echo("")
    return not failed


@app.command()
def works(ctx: typer.Context):
    """List the works in the library."""
    db = _db(ctx)
    cat = None
    for w in Q.works(db):
        if w["category"] != cat:
            cat = w["category"]
            typer.echo(f"\n## {cat}")
        by = f"{w['author']}, " if w["author"] else ""
        typer.echo(f"- **{w['id']}** — {by}*{w['title']}* ({w['year']}); {w['tradition']}")
        tags = f"  [{w['tags']}]" if w["tags"] else ""
        typer.echo(f"  {w['page_note']}{tags}")


def rerank_search(db: Q.Connection, judge: R.Judge, query, works, within, k, include_apparatus, cats,
                  tags, pool: int = 400):
    """Hybrid candidates, pooled round-robin across works (every work's best candidate first),
    then judged by Jev. Returns [(Hit, probability or None)]."""
    cand = V.hybrid_search(db, query, works, within, max(k * 3, 5), include_apparatus, cats, tags)
    rank_in_work: dict[str, int] = {}
    order = []
    for h in cand:
        rank_in_work[h.work_id] = rank_in_work.get(h.work_id, 0) + 1
        order.append((rank_in_work[h.work_id], -h.score, h))
    cand = [h for *_, h in sorted(order, key=lambda t: (t[0], t[1]))][:pool]
    return rerank_hits(db, judge, query, cand, k, threads=16)


@app.command()
def search(
    ctx: typer.Context,
    query: str,
    works: Optional[str] = typer.Option(None, "--works", "-w", help="Comma-separated work IDs"),
    within: Optional[str] = typer.Option(None, help="Only inside this node's subtree"),
    k: int = typer.Option(3, "--k", "-k", help="Results per work"),
    all_: bool = typer.Option(False, "--all", help="Include study aids / apparatus"),
    category: Optional[str] = typer.Option(None, "--category", "-c",
                                 help="Folder(s) under texts/, comma-separated: theology, theology/systematic, "
                                      "standards, standards/confessions, apologetics, history, practical, "
                                      "ministry, commentaries, reference, background, fathers — or 'all'. Default: theology "
                                      "(all categories when --tag is given). Ignored with --works/--within."),
    tag: Optional[str] = typer.Option(None, "--tag", "-t", help="Only works with any of these tags (comma-separated)"),
    keyword: bool = typer.Option(False, "--keyword", help="Keyword (BM25) ranking only, without vectors"),
    rerank: bool = typer.Option(False, "--rerank", "-r",
                                help="Rerank candidates with Jev (TypeSafe): best for plain-English questions"),
    pool: int = typer.Option(400, "--pool", help="With --rerank: most candidates sent for judging"),
):
    """Search, balanced across works (top K nodes per work).

    Default ranking fuses keyword (BM25) and local vector similarity, so a question in everyday
    words finds passages that use the books' vocabulary. A query that is just a Bible reference
    lists sermons on that text, then passages citing it. --rerank asks Jev whether each candidate
    actually addresses the question (copyrighted works are not sent and keep their order)."""
    category = category or ("all" if tag else "theology")
    cats = None if category == "all" else category.split(",")
    wl = works.split(",") if works else None
    tl = tag.split(",") if tag else None
    use_vectors = not keyword and V.available(_settings(ctx).index_db)
    db = _db(ctx)
    probs: list = []
    if rerank and use_vectors and not Q._refs(query):
        judge = _judge(ctx)
        pairs = rerank_search(db, judge, query, wl, within, k, all_, cats, tl, pool)
        hits, probs = [h for h, _ in pairs], [p for _, p in pairs]
        n_err, first = judge.failures
        if n_err:
            typer.echo(f"**Note: {n_err} of the Jev judgments failed** ({first}). Those candidates keep "
                       "their search order, marked *not judged*.\n")
    elif use_vectors:
        hits = V.hybrid_search(db, query, wl, within, k, all_, cats, tl)
    elif rerank and not keyword and not Q._refs(query):
        typer.echo("**Note: --rerank was not applied.** The vectors are out of date with the index, so this "
                   "is keyword search only. Run `uv run st index` to fix it.\n")
        hits = Q.search(db, query, wl, within, k, all_, cats, tl)
    else:
        hits = Q.search(db, query, wl, within, k, all_, cats, tl)
    if not hits:
        typer.echo("No matches.")
        return
    for i, h in enumerate(hits):
        p = probs[i] if probs else None
        why = "licence keeps it from judges" if probs and not licence.may_send(h.work_id, "judges") else "not judged"
        tagp = f" · jev {p:.2f}" if p is not None else (f" · not reranked ({why})" if probs else "")
        typer.echo(f"- `{h.node_id}` ({h.level}, {_size(h.words)}) — {h.cite}{tagp}")
        typer.echo(f"  {h.path}")
        typer.echo(f"  > {h.snippet}")


@app.command()
def toc(ctx: typer.Context, node: str, depth: int = typer.Option(1, "--depth", "-d")):
    """Outline of a work or node: children with sizes (and summaries, when present)."""
    db = _db(ctx)
    w = db.execute("SELECT * FROM works WHERE id=?", (node,)).fetchone()
    if w:
        typer.echo(f"# {w['author']}, {w['title']}")
    else:
        n = Q.get(db, node)
        typer.echo(f"# {Q.path_str(db, node)}  ({_size(n['total_words'])}; own text {_size(n['own_words'])})")

    def show(nid: str, d: int, indent: str):
        for c in Q.children(db, nid):
            extra = f" — {c['summary']}" if c["summary"] else ""
            kind = f" [{c['kind']}]" if c["kind"] != "body" else ""
            pages = f", p. {c['page_start']}" if c["page_start"] else ""
            typer.echo(f"{indent}- `{c['id']}` {c['heading']} ({_size(c['total_words'])}{pages}){kind}{extra}")
            if d > 1:
                show(c["id"], d - 1, indent + "  ")

    show(node, depth, "")


@app.command()
def read(ctx: typer.Context, node: str, max_words: int = typer.Option(3000, "--max-words", "-m"),
         pages: bool = typer.Option(False, "--pages", help="Keep <!-- p.N --> page markers")):
    """Read a node. Includes its children if the whole fits in --max-words;
    otherwise shows its own text plus the outline of its children."""
    typer.echo(node_markdown(_db(ctx), node, max_words, pages))


@app.command()
def find(ctx: typer.Context,
         query: str = typer.Argument(..., help='Words (all must appear) and/or "an exact phrase"'),
         within: str = typer.Option(..., "--within", "-i", help="Node or work ID to look inside, or 'all' for the whole library"),
         limit: int = typer.Option(5, "--limit", "-n"),
         word: bool = typer.Option(False, "--word", "-W", help="Whole words only: 'Paris' without 'parish'")):
    """Find the paragraphs inside a section (or a whole work) that contain a phrase or words,
    with their section ID, page and citation. Use it instead of grep for long sections.
    Words match as prefixes ('predestinat') unless --word is given."""
    db = _db(ctx)
    total, hits = Q.find(db, query, within, limit, whole_words=word)
    if not hits:
        typer.echo(f"No paragraph in `{within}` contains that.")
        return
    typer.echo(f"{total} matching paragraph{'s' if total != 1 else ''} in `{within}`"
               + (f" (showing {len(hits)}; use -n for more)" if total > len(hits) else "") + "\n")
    for nid, page, excerpt in hits:
        typer.echo(f"- `{nid}` — {Q.cite(db, nid, page)}")
        typer.echo(f"  > {excerpt}\n")


@app.command()
def near(ctx: typer.Context, node: str):
    """Parent, previous and next sibling of a node."""
    db = _db(ctx)
    n = Q.get(db, node)
    sib = Q.children(db, n["parent_id"])
    i = [s["id"] for s in sib].index(node)
    par = db.execute("SELECT * FROM nodes WHERE id=?", (n["parent_id"],)).fetchone()
    typer.echo(f"- parent: `{n['parent_id']}` {par['heading'] if par else '(work)'}")
    if i > 0:
        typer.echo(f"- previous: `{sib[i-1]['id']}` {sib[i-1]['heading']} ({_size(sib[i-1]['total_words'])})")
    if i + 1 < len(sib):
        typer.echo(f"- next: `{sib[i+1]['id']}` {sib[i+1]['heading']} ({_size(sib[i+1]['total_words'])})")


@app.command()
def sources(ctx: typer.Context, nodes: list[str] = typer.Argument(..., help="Node IDs")):
    """A readable Sources list: one bullet per node with author, book, headings and pages."""
    db = _db(ctx)
    for n in nodes:
        typer.echo(f"- {Q.source_line(db, n)}")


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
    f = people_index.family(db, p["id"])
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


LOG_KINDS = ["slow-lookup", "user-unhappy", "author-missed", "tool-gap", "repeated-procedure", "data-problem"]


@app.command("log-improvement")
def log_improvement(kind: str = typer.Option(..., "--kind", "-k", help="One of: " + ", ".join(LOG_KINDS)),
                    what: str = typer.Option(..., "--what", help="What happened"),
                    suggestion: str = typer.Option("", "--suggestion", help="What might fix it"),
                    evidence: str = typer.Option("", "--evidence", help="Conversation, node IDs, queries tried")):
    """Append an entry to improvements/log.md (study mode's only way to write there)."""
    if kind not in LOG_KINDS:
        raise SystemExit(f"--kind must be one of: {', '.join(LOG_KINDS)}")
    entry = [f"\n### {date.today().isoformat()} · {kind} · open", f"**What happened:** {what.strip()}"]
    if suggestion:
        entry.append(f"**Suggestion:** {suggestion.strip()}")
    if evidence:
        entry.append(f"**Evidence:** {evidence.strip()}")
    log = ROOT / "improvements" / "log.md"
    log.parent.mkdir(exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        f.write("\n".join(entry) + "\n")
    typer.echo(f"Logged ({kind}).")


@app.command("server")
def server(ctx: typer.Context):
    """Run the lookup service: st commands are handed to it and start warm (st.server). Theo
    starts one itself; run this for terminal study mode, or leave it out (commands still work)."""
    serve(app, _settings(ctx))


@app.command("save-conversation", hidden=True)
def save_conversation(ctx: typer.Context):
    """Stop hook: read the hook JSON on stdin and save the session as Markdown. Never fails loudly."""
    hook: dict = {}
    try:
        hook = json.load(sys.stdin)
        settings = _settings(ctx)
        conversation.save(hook["session_id"], Path(hook["transcript_path"]), settings.index_db, settings.hidden,
                          settings.reader_settings)
    except Exception as e:                      # a hook must never break the chat
        conversation.HOOK_ERRORS.parent.mkdir(exist_ok=True)
        with open(conversation.HOOK_ERRORS, "a") as f:
            when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"{when} session {hook.get('session_id', '?') if isinstance(hook, dict) else '?'} save-conversation: {e!r}\n")


@app.command()
def cite(ctx: typer.Context, node: str):
    """Citation for a node in the author's own divisions."""
    db = _db(ctx)
    Q.get(db, node)
    typer.echo(Q.cite(db, node))


if __name__ == "__main__":
    app(obj=load_settings())
