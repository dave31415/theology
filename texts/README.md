# Source texts

One folder per category. Never modify the files: `st ingest` reads them and writes the master
copy to `data/books/<category>/<work>/`. Bibles go straight into the index. Every work also has
tags in `src/st/ingest/run.py` (`TAGS`) for tradition and era, e.g. `reformed`, `puritan`,
`westminster`, `19th-century`. Filter by tag with `st search … -t puritan`.

| Folder | Contents | Status |
|---|---|---|
| `bibles/` | KJV, ASV, BSB, Statenvertaling, Greek TR, Hebrew WLC | see `bibles/README.md` |
| `standards/` | `confessions/`, `catechisms/`, `church_order/`: the Westminster Standards (PCA text) and other Reformed standards | see each README |
| `theology/systematic/` | Hodge, Strong, Grudem, Berkhof, Bavinck (*Wonderful Works*), Boyce, **Calvin's *Institutes*** | |
| `theology/monographs/` | Works on a single doctrine: **Edwards, *Freedom of the Will*** | starter |
| `commentaries/` | **Calvin's commentaries** (45 vols), **Matthew Henry on the whole Bible** (6 vols), from CCEL | growing |
| `reference/` | **Easton's *Illustrated Bible Dictionary***, **Hitchcock's *Bible Names*** | starter |
| `apologetics/` | **Bavinck, *The Philosophy of Revelation*** (1909, a genuine translation), **Orr, *The Christian View of God and the World***, **Butler, *The Analogy of Religion*** | starter |
| `history/` | **Schaff, *History of the Christian Church* vol. 8 (the Swiss Reformation)**, **Schaff, *Creeds of Christendom* vol. 1 (the history of the creeds)** | starter |
| `practical/` | Devotion and the Christian life: **Owen, *Of the Mortification of Sin***, **Edwards, *Religious Affections*** | starter |
| `ministry/` | **Baxter, *The Reformed Pastor***, **Spurgeon, *Commenting and Commentaries*** | starter |
| `sermons/` | Spurgeon, *The New Park Street and Metropolitan Tabernacle Pulpit*, all 63 volumes (1855–1917, 3,557 sermons) | see `sermons/README.md` |

## The books added in bold

These are public-domain CCEL ThML files (`https://ccel.org/ccel/<initial>/<author>/<book>.xml`),
downloaded on 2026-11-27 and read by the general-purpose importer `src/st/ingest/thml.py`:
- Each book keeps its own divisions.
- CCEL page breaks become print-page citations, where the edition has them.
- Notes become footnotes.

Calvin's *Institutes* is the Beveridge translation. Its CCEL page numbers run continuously
through a multi-volume edition, which is why Book 3 cites as p. 2035, so cite it by book and
chapter.

Not on CCEL: Kuyper's *Lectures on Calvinism* (CCEL has only page images), Warfield and Machen.
They are public domain and could come from archive.org or Project Gutenberg later.

## Adding a CCEL book

Add an entry to `catalog.yaml` (display name, author, title, year, tradition, tags, licence) with
the file's path, URL and SHA-256, naming the file `Author_Title.xml`. Add a line to `registry()` in
`src/st/ingest/run.py` using `_ccel(id, author, title, year, tradition, category, short,
levels=[…])`. Then run `uv run st fetch && uv run st ingest <id> && uv run st index`.
