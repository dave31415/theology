# Systematic Theology Library

A personal study tool that answers questions in systematic theology **from a library of source
texts**, with citations to the page or section, using [Claude Code](https://claude.com/claude-code)
as the chat interface. Its perspective is Reformed, specifically that of the Presbyterian Church
in America: the Westminster Standards, in the PCA's text, are the confessional reference point.
Other traditions are presented fairly for comparison.

The library includes:
- **Scripture:** 12 public-domain Bibles, including the KJV, the Revised Version, the Geneva
  Bible, the Greek TR and SBLGNT, the Hebrew WLC and the Septuagint.
- **Standards:** the Westminster Standards (PCA text), the creeds, the Three Forms of Unity, the
  Scots, Second Helvetic, Thirty-Nine Articles, Savoy and 1689 confessions, and the 1645
  Westminster Form of Government and Directory for Worship.
- **Systematic theology:** Calvin, Hodge, Strong, Berkhof, Boyce, Bavinck and Grudem.
- **Starter shelves:** commentaries, reference, apologetics, history, practical divinity and
  ministry (Owen, Edwards, Baxter, Butler, Orr, Schaff, Calvin on Romans, Matthew Henry…).

How it fits together:
- **Each book keeps its own structure.** Hodge's volumes, parts and §s, the WCF's chapters and
  sections, Heidelberg's Lord's Days, and so on.
- **`st`** is a command-line tool over a SQLite full-text index: search, outlines, reading,
  finding within a section, citations, and Bible lookup.
- **Study mode** (`study/`) is a Claude Code session whose instructions say to answer from the
  books, cite everything, quote only verbatim, and keep general knowledge separate.

See `DESIGN.md` for the full design.

## The texts are not in this repository

Some of the books are under copyright, so this repository holds only code and *recipes*.
`catalog.yaml` lists every work and source file with its URL, licence and checksum, and `st fetch`
downloads them from the original sites: CCEL, eBible.org, pcaac.org, and pinned GitHub
collections.

Four books can't be downloaded and must be supplied by you, at the paths given in
`catalog.yaml`:

| Book | Why |
|---|---|
| Grudem, *Systematic Theology* | © Zondervan/IVP |
| Bavinck, *The Wonderful Works of God* (Monergism 2024 edition) | © 2024 |
| Strong, *Systematic Theology* (1907) and Boyce, *Abstract of Systematic Theology* (1887) | Public domain, but the PDFs' source wasn't recorded. The importers expect these particular files. |

Any book that's missing is simply skipped.

## Setup

Requirements: Python 3.12 with [uv](https://docs.astral.sh/uv/), Poppler (`pdftotext`, `pdfinfo`)
and Claude Code.

```sh
uv sync
uv run st fetch      # download the public sources into texts/ (~130 MB)
                     # copy any user-supplied books into place, as listed by st fetch
uv run st ingest     # extract every work into data/books/
uv run st index      # build data/theology.db
```

## Use

```sh
cd study && claude                    # ask questions in plain language
```

Or browse by hand:

```sh
uv run st search "justification forensic" -k 2
uv run st search "mortify sin" -c practical
uv run st read wcf.11.1
uv run st find "secondary helps" -i calvin_inst.b1.ch8
uv run st verse "Rom 5:12" -v kjv,rv,geneva,sblgnt
uv run st --help
```

Study mode saves each conversation to `conversations/` (not tracked). It records problems it
notices in `improvements/log.md`, which are reviewed and fixed in development sessions.

## Licence

The code is MIT-licensed (see `LICENSE`). The source texts keep their own licences, recorded in
`catalog.yaml` and the READMEs under `texts/`. Notably, the SBL Greek New Testament is CC BY 4.0
(© 2010 Society of Biblical Literature and Logos Bible Software), and the Reformed Standards
compendium is Apache-2.0.
