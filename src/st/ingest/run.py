"""Build every work's tree from texts/<category>/ and write it to data/books/<category>/."""

from __future__ import annotations

import importlib
import subprocess
from functools import partial

from st.books import BOOKS_DIR, ROOT, write_work

TEXTS = ROOT / "texts"
BOOKS = ["hodge", "strong", "grudem", "berkhof", "bavinck", "boyce"]


def _book(wid: str):
    return importlib.import_module(f"st.ingest.books.{wid}").build(TEXTS / "theology" / "systematic")


def _spurgeon():
    from st.ingest.spurgeon import build
    return build(TEXTS)


def _ccel(path, wid, author, title, year, tradition, category, short="", **kw):
    from st.ingest.thml import Spec, build
    return partial(build, Spec(TEXTS / category / path, wid, author, title, year, tradition, category,
                               short=short, **kw))


# cross-cutting tags (tradition, era); kept here so every work's tags are visible in one place
TAGS = {
    "hodge": ["reformed", "presbyterian", "old-princeton", "19th-century"],
    "strong": ["baptist", "19th-century", "20th-century"],
    "grudem": ["evangelical", "reformed-baptist", "modern"],
    "berkhof": ["reformed", "dutch-reformed", "20th-century"],
    "bavinck": ["reformed", "dutch-reformed", "20th-century"],
    "boyce": ["baptist", "reformed-baptist", "19th-century"],
    "calvin_inst": ["reformed", "reformation"],
    "wcf": ["reformed", "presbyterian", "westminster", "pca"], "wsc": ["reformed", "presbyterian", "westminster", "pca"],
    "wlc": ["reformed", "presbyterian", "westminster", "pca"],
    "fog": ["reformed", "presbyterian", "westminster", "historical"],
    "dpw": ["reformed", "presbyterian", "westminster", "historical"],
    "belgic": ["reformed", "three-forms-of-unity"], "hc": ["reformed", "three-forms-of-unity"],
    "dort": ["reformed", "three-forms-of-unity"], "scots": ["reformed", "presbyterian", "reformation"],
    "helvetic2": ["reformed", "reformation"], "art39": ["anglican", "reformation"],
    "savoy": ["reformed", "congregational", "puritan"], "lbcf": ["reformed-baptist", "baptist", "puritan"],
    "cyc": ["reformed", "presbyterian"], "creeds": ["ancient", "ecumenical"],
    "edwards_will": ["reformed", "puritan", "american", "18th-century"],
    "edwards_affections": ["reformed", "puritan", "american", "18th-century"],
    "owen_mort": ["reformed", "puritan"], "baxter_pastor": ["puritan"],
    "spurgeon_comment": ["reformed-baptist", "baptist", "19th-century"],
    "calvin_romans": ["reformed", "reformation"], "henry_nt": ["reformed", "puritan", "presbyterian"],
    "bavinck_revelation": ["reformed", "dutch-reformed", "20th-century"],
    "orr_view": ["reformed", "presbyterian", "scottish", "19th-century"],
    "butler_analogy": ["anglican", "18th-century", "evidentialist"],
    "schaff_hcc8": ["reformation", "19th-century"], "schaff_creeds1": ["19th-century"],
    "easton": ["19th-century"], "hitchcock": ["19th-century"],
    "spurgeon_mtp": ["reformed-baptist", "baptist", "19th-century"],
}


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
        "calvin_inst": _ccel("calvin_institutes.xml", "calvin_inst", "John Calvin",
                             "Institutes of the Christian Religion", 1559, "Reformed", "theology/systematic",
                             "Inst.", levels=["Book", "Chapter"]),
        "edwards_will": _ccel("edwards_freedom_of_the_will.xml", "edwards_will", "Jonathan Edwards",
                              "Freedom of the Will", 1754, "Reformed (New England)", "theology/monographs",
                              "Freedom of the Will", levels=["Part", "Section"]),
        # reference
        "easton": _ccel("easton_bible_dictionary.xml", "easton", "M. G. Easton", "Illustrated Bible Dictionary",
                        1897, "Scottish Presbyterian", "reference", "Bible Dict.", levels=["Letter", "Entry"]),
        "hitchcock": _ccel("hitchcock_bible_names.xml", "hitchcock", "Roswell D. Hitchcock",
                           "Bible Names Dictionary", 1869, "American Presbyterian", "reference", "Bible Names",
                           levels=["Letter", "Entry"]),
        # commentaries
        "calvin_romans": _ccel("calvin_romans.xml", "calvin_romans", "John Calvin", "Commentary on Romans",
                               1540, "Reformed", "commentaries", "Romans", levels=["Chapter", "Section"]),
        "henry_nt": _ccel("henry_acts_revelation.xml", "henry_nt", "Matthew Henry",
                          "Commentary on the Whole Bible, vol. 6: Acts to Revelation", 1714,
                          "English Presbyterian (Nonconformist)", "commentaries", "Commentary",
                          levels=["Book", "Chapter", "Section"]),
        # apologetics
        "bavinck_revelation": _ccel("bavinck_philosophy_of_revelation.xml", "bavinck_revelation", "Herman Bavinck",
                                    "The Philosophy of Revelation", 1909, "Dutch Reformed", "apologetics",
                                    "Phil. of Revelation", levels=["Lecture"]),
        "orr_view": _ccel("orr_christian_view.xml", "orr_view", "James Orr",
                          "The Christian View of God and the World", 1893, "Scottish Presbyterian (United Presbyterian)",
                          "apologetics", "Christian View", levels=["Lecture"]),
        "butler_analogy": _ccel("butler_analogy.xml", "butler_analogy", "Joseph Butler", "The Analogy of Religion",
                                1736, "Anglican", "apologetics", "Analogy", levels=["Part", "Chapter"]),
        # history
        "schaff_hcc8": _ccel("schaff_history_vol8.xml", "schaff_hcc8", "Philip Schaff",
                             "History of the Christian Church, vol. 8: The Swiss Reformation", 1892,
                             "German Reformed (Mercersburg)", "history", "History VIII",
                             levels=["Part", "Chapter", "Section"]),
        "schaff_creeds1": _ccel("schaff_creeds_vol1.xml", "schaff_creeds1", "Philip Schaff",
                                "The Creeds of Christendom, vol. 1: The History of Creeds", 1877,
                                "German Reformed (Mercersburg)", "history", "Creeds I",
                                levels=["Chapter", "Section", "Subsection"]),
        # practical
        "owen_mort": _ccel("owen_mortification.xml", "owen_mort", "John Owen",
                           "Of the Mortification of Sin in Believers", 1656, "Reformed (Puritan)", "practical",
                           "Mortification", levels=["Chapter"]),
        "edwards_affections": _ccel("edwards_religious_affections.xml", "edwards_affections", "Jonathan Edwards",
                                    "A Treatise Concerning Religious Affections", 1746, "Reformed (New England)",
                                    "practical", "Religious Affections", levels=["Part", "Section"]),
        # ministry
        "baxter_pastor": _ccel("baxter_reformed_pastor.xml", "baxter_pastor", "Richard Baxter", "The Reformed Pastor",
                               1656, "English Puritan", "ministry", "Reformed Pastor",
                               levels=["Chapter", "Section", "Subsection"]),
        "spurgeon_comment": _ccel("spurgeon_commenting.xml", "spurgeon_comment", "C. H. Spurgeon",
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
    return reg


CORRECTIONS = ROOT / "data" / "corrections.yaml"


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
            raise SystemExit(f"Unknown work {wid!r}; known: {', '.join(reg)}")
        try:
            work = reg[wid]()
        except (FileNotFoundError, OSError, subprocess.CalledProcessError) as e:
            done.append(f"{wid}: skipped, source file missing ({e.__class__.__name__}); see sources.yaml")
            continue
        work.tags = TAGS.get(wid, work.tags)
        done += apply_corrections(work)
        write_work(work, BOOKS_DIR)
        done.append(f"{wid}: {len(list(work.root.walk())) - 1} nodes, {work.root.total_words:,} words")
    return done
