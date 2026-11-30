"""Build every work's tree from texts/<category>/ and write it to data/books/<category>/."""

from __future__ import annotations

import importlib
import subprocess
from functools import partial

from st.books import write_work
from st.errors import NotFound
from st.paths import BOOKS_DIR, ROOT, TEXTS
BOOKS = ["hodge", "strong", "grudem", "berkhof", "bavinck", "boyce"]


def _book(wid: str):
    return importlib.import_module(f"st.ingest.books.{wid}").build(TEXTS / "theology" / "systematic")


def _spurgeon():
    from st.ingest.spurgeon import build
    return build(TEXTS)


def _ccel(wid, author, title, year, tradition, category, short="", **kw):
    """A CCEL ThML book; its file comes from catalog.yaml."""
    from st import catalog
    from st.ingest.thml import Spec, build
    return lambda: build(Spec(catalog.path(wid), wid, author, title, year, tradition, category,
                              short=short, **kw))


def _from_catalog() -> dict:
    """Works whose catalog entry says how to import them (ingest: {importer: ccel, ...}), so a
    CCEL book needs only its catalog entry."""
    from st import catalog
    out = {}
    for wid, e in catalog.entries().items():
        how = e.ingest or {}
        if how.get("importer") != "ccel":
            continue
        out[wid] = _ccel(wid, e.author, e.title, e.year, e.tradition, e.category,
                         (e.cite or {}).get("abbr", ""), levels=how.get("levels", ["Book", "Chapter", "Section"]),
                         commentary=bool(how.get("commentary")))
    return out


def registry() -> dict:
    """Work ID → zero-argument builder, in the order `st ingest` runs them."""
    from st.ingest.confessional import compendium as C
    from st.ingest.confessional import westminster as W
    conf = TEXTS / "standards" / "confessions" / "compendium"
    cat = TEXTS / "standards" / "catechisms" / "compendium"
    pca_c = TEXTS / "standards" / "confessions" / "westminster_pca"
    pca_k = TEXTS / "standards" / "catechisms" / "westminster_pca"
    order = TEXTS / "standards" / "church_order" / "compendium"
    reg = {wid: partial(_book, wid) for wid in BOOKS}
    reg |= {
        # confessions
        "wcf": partial(W.build_wcf, pca_c),
        "creeds": partial(C.creeds, conf),
        "belgic": partial(C.articles, conf, "belgic-confession", "belgic", "BC", "The Belgic Confession",
                          1561, "Reformed (Dutch)"),
        "dort": partial(C.dort, conf),
        "scots": partial(C.articles, conf, "scots-confession", "scots", "Scots Conf.",
                         "The Scots Confession", 1560, "Reformed (Scottish)", level="Chapter"),
        "helvetic2": partial(C.articles, conf, "second-helvetic", "helvetic2", "2nd Helv.",
                             "The Second Helvetic Confession", 1566, "Reformed (Swiss)", level="Chapter",
                             file_level="Chapter"),
        "art39": partial(C.articles, conf, "39-articles", "art39", "39 Articles,", "The Thirty-Nine Articles",
                         1571, "Anglican (Reformed)", roman=True),
        "savoy": partial(C.chapters_articles, conf, "savoy", "savoy", "Savoy", "The Savoy Declaration",
                         1658, "Reformed (Congregational)"),
        "lbcf": partial(C.chapters_articles, conf, "1689-confession", "lbcf", "LBCF",
                        "The Second London Baptist Confession (1689)", 1689, "Reformed Baptist"),
        # catechisms
        "wsc": partial(W.build_catechism, pca_k, "wsc"),
        "wlc": partial(W.build_catechism, pca_k, "wlc"),
        "hc": partial(C.heidelberg, cat),
        "cyc": partial(C.young_children, cat),
        # theology
        "calvin_inst": _ccel("calvin_inst", "John Calvin",
                             "Institutes of the Christian Religion", 1559, "Reformed", "theology/systematic",
                             "Inst.", levels=["Book", "Chapter"]),
        "edwards_will": _ccel("edwards_will", "Jonathan Edwards",
                              "Freedom of the Will", 1754, "Reformed (New England)", "theology/monographs",
                              "Freedom of the Will", levels=["Part", "Section"]),
        # reference
        "easton": _ccel("easton", "M. G. Easton", "Illustrated Bible Dictionary",
                        1897, "Scottish Presbyterian", "reference", "Bible Dict.", levels=["Letter", "Entry"]),
        "hitchcock": _ccel("hitchcock", "Roswell D. Hitchcock",
                           "Bible Names Dictionary", 1869, "American Presbyterian", "reference", "Bible Names",
                           levels=["Letter", "Entry"]),
        # commentaries
        "calvin_romans": _ccel("calvin_romans", "John Calvin", "Commentary on Romans",
                               1540, "Reformed", "commentaries", "Romans", levels=["Chapter", "Section"], commentary=True),
        "henry_nt": _ccel("henry_nt", "Matthew Henry",
                          "Commentary on the Whole Bible, vol. 6: Acts to Revelation", 1714,
                          "English Presbyterian (Nonconformist)", "commentaries", "Commentary",
                          levels=["Book", "Chapter", "Section"], commentary=True),
        # apologetics
        "bavinck_revelation": _ccel("bavinck_revelation", "Herman Bavinck",
                                    "The Philosophy of Revelation", 1909, "Dutch Reformed", "apologetics",
                                    "Phil. of Revelation", levels=["Lecture"]),
        "orr_view": _ccel("orr_view", "James Orr",
                          "The Christian View of God and the World", 1893, "Scottish Presbyterian (United Presbyterian)",
                          "apologetics", "Christian View", levels=["Lecture"]),
        "butler_analogy": _ccel("butler_analogy", "Joseph Butler", "The Analogy of Religion",
                                1736, "Anglican", "apologetics", "Analogy", levels=["Part", "Chapter"]),
        # history
        "schaff_hcc8": _ccel("schaff_hcc8", "Philip Schaff",
                             "History of the Christian Church, vol. 8: The Swiss Reformation", 1892,
                             "German Reformed (Mercersburg)", "history", "History VIII",
                             levels=["Part", "Chapter", "Section"]),
        "schaff_creeds1": _ccel("schaff_creeds1", "Philip Schaff",
                                "The Creeds of Christendom, vol. 1: The History of Creeds", 1877,
                                "German Reformed (Mercersburg)", "history", "Creeds I",
                                levels=["Chapter", "Section", "Subsection"]),
        # practical
        "owen_mort": _ccel("owen_mort", "John Owen",
                           "Of the Mortification of Sin in Believers", 1656, "Reformed (Puritan)", "practical",
                           "Mortification", levels=["Chapter"]),
        "edwards_affections": _ccel("edwards_affections", "Jonathan Edwards",
                                    "A Treatise Concerning Religious Affections", 1746, "Reformed (New England)",
                                    "practical", "Religious Affections", levels=["Part", "Section"]),
        # ministry
        "baxter_pastor": _ccel("baxter_pastor", "Richard Baxter", "The Reformed Pastor",
                               1656, "English Puritan", "ministry", "Reformed Pastor",
                               levels=["Chapter", "Section", "Subsection"]),
        "spurgeon_comment": _ccel("spurgeon_comment", "C. H. Spurgeon",
                                  "Commenting and Commentaries", 1876, "Reformed Baptist", "ministry",
                                  "Commenting", levels=["Lecture"]),
        # sermons
        "spurgeon_mtp": _spurgeon,
        # church order (historical Westminster documents)
        "fog": partial(C.sections, order, "government", "fog", "Form of Govt.",
                       "The Form of Presbyterial Church-Government", 1645, first_title="Prefatory Acts"),
        "dpw": partial(C.sections, order, "directory-for-publick-worship", "dpw", "Directory",
                       "The Directory for the Publick Worship of God", 1645),
    }
    reg |= {k: v for k, v in _from_catalog().items() if k not in reg}
    return reg


CORRECTIONS = ROOT / "data" / "corrections.yaml"


def _apply_catalog(work) -> None:
    """catalog.yaml is the source of truth for a work's descriptive metadata; the importer
    supplies the tree, levels and file layout."""
    from st import catalog
    e = catalog.work(work.id)
    work.author = e.author if e.author is not None else work.author
    work.title = e.title or work.title
    work.year = e.year or work.year
    work.tradition = e.tradition or work.tradition
    work.category = e.category or work.category
    work.short = e.cite.get("abbr", work.short) if e.cite.get("style") != "classic" else work.short
    work.page_note = e.page_note if e.page_note is not None else work.page_note
    work.tags = list(e.tags)


def apply_corrections(work) -> list[str]:
    """Apply data/corrections.yaml to a freshly built work; returns warnings."""
    import yaml
    if not CORRECTIONS.exists():
        return []
    fixes = (yaml.safe_load(CORRECTIONS.read_text()) or {}).get(work.id) or []
    nodes = {n.id: n for n in work.root.walk()}
    warn = []
    for f in fixes:
        n = nodes.get(f["node"])
        if n is None or f["find"] not in n.text:
            warn.append(f"{work.id}: correction not applied (text not found): {f['node']} {f['find']!r}")
            continue
        n.text = n.text.replace(f["find"], f["replace"])
    return warn


def ingest(work_ids: list[str] | None = None) -> list[str]:
    reg = registry()
    done = []
    for wid in work_ids or list(reg):
        if wid not in reg:
            raise NotFound(f"Unknown work {wid!r}; known: {', '.join(reg)}")
        try:
            work = reg[wid]()
        except (FileNotFoundError, OSError, subprocess.CalledProcessError) as e:
            done.append(f"{wid}: skipped, source file missing ({e.__class__.__name__}); see catalog.yaml")
            continue
        _apply_catalog(work)
        done += apply_corrections(work)
        write_work(work, BOOKS_DIR)
        done.append(f"{wid}: {len(list(work.root.walk())) - 1} nodes, {work.root.total_words:,} words")
    return done
