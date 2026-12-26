# Source texts

One folder per category. Never modify the files: `st ingest` reads them and writes the master
copy to `data/books/<category>/<work>/`. Bibles go straight into the index. Every work also has
tags in `src/st/ingest/run.py` (`TAGS`) for tradition and era, e.g. `reformed`, `puritan`,
`westminster`, `19th-century`. Filter by tag with `st search … -t puritan`.

| Folder | Contents | Status |
|---|---|---|
| `bibles/` | KJV, ASV, BSB, Statenvertaling, Greek TR, Hebrew WLC | see `bibles/README.md` |
| `standards/` | `confessions/`, `catechisms/`, `church_order/`: the Westminster Standards (American text) and other Reformed standards, plus **Luther's Large Catechism**, **Melanchthon's *Apology of the Augsburg Confession*** and **Luther's *Smalcald Articles*** | see each README |
| `theology/systematic/` | Hodge, Strong, Berkhof, Boyce, **Calvin's *Institutes***, **Watson, *A Body of Divinity***, ***The Ten Commandments*** and ***The Lord's Prayer***, **Aquinas, *Summa Theologica*** | |
| `theology/monographs/` | Works on a single doctrine: **Edwards, *Freedom of the Will***, **Owen, *The Death of Death***, **Owen, *The Doctrine of Justification by Faith***, **Owen, *Pneumatologia***, **Owen, *The Doctrine of the Saints' Perseverance***, **Kuyper, *The Work of the Holy Spirit***, **Fisher, *The Marrow of Modern Divinity***, **Anselm, *Proslogium*, *Monologium*, *Cur Deus Homo***, ***The Works of Jonathan Edwards*** (2 vols.), **Arminius, *Works* (3 vols.)** | starter |
| `commentaries/` | **Calvin's commentaries** (45 vols), **Matthew Henry on the whole Bible** (6 vols), **Jamieson-Fausset-Brown on the whole Bible**, **Barnes, *Notes on the New Testament***, **Hodge on Ephesians**, **Wesley, *Notes on the Bible***, **George Adam Smith, *The Book of Isaiah*** (2 vols, Expositor's Bible), **Westcott, *The Epistle to the Hebrews***, from CCEL | growing |
| `reference/` | **Easton's *Illustrated Bible Dictionary***, **Smith's *Bible Dictionary***, **Hitchcock's *Bible Names*** | starter |
| `background/` | Biblical history, geography, customs and archaeology: **Josephus, *Complete Works*** (Whiston), **Edersheim, *The Life and Times of Jesus the Messiah*, *Sketches of Jewish Social Life* and *The Temple***, **Ramsay, *St. Paul the Traveller and the Roman Citizen*** | starter |
| `apologetics/` | **Bavinck, *The Philosophy of Revelation*** (1909, a genuine translation), **Orr, *The Christian View of God and the World***, **Butler, *The Analogy of Religion***, **Paley, *A View of the Evidences of Christianity*** | starter |
| `fathers/` | **ANF vol. 1: the Apostolic Fathers, Justin Martyr and Irenaeus**; **NPNF Series I vols. 1–3 and 5: Augustine** (*Confessions*, *City of God*, *On Christian Doctrine*, *On the Trinity*, the *Enchiridion*, the anti-Pelagian writings); **NPNF Series II vol. 1: Eusebius (*Church History*, *Life of Constantine*)**, **vol. 4: Athanasius**, **vol. 9: Hilary of Poitiers and John of Damascus**, **vol. 14: the Seven Ecumenical Councils** | starter |
| `history/` | **Schaff, *History of the Christian Church* vol. 8 (the Swiss Reformation)**, **Schaff, *Creeds of Christendom* vols. 1–3 (the history of the creeds; the Greek and Latin creeds; the Protestant creeds)** | starter |
| `practical/` | Devotion and the Christian life: **Owen, *Of the Mortification of Sin***, **Owen, *Of Temptation***, **Owen, *Indwelling Sin***, **Flavel, *The Method of Grace***, **Edwards, *Religious Affections***, **Ryle, *Holiness***, **Wesley, *Sermons on Several Occasions***, **Bunyan, *The Pilgrim's Progress*** | starter |
| `ministry/` | **Baxter, *The Reformed Pastor***, **Spurgeon, *Commenting and Commentaries*** | starter |
| `geo/` | OpenBible.info's Bible Geocoding Data (CC BY 4.0): every place the Bible names, with its verses and proposed modern sites, for maps (`st places`, maps in answers) | support files, not a work |
| `people/` | Theographic Bible Metadata (CC BY-SA 4.0): every person the Bible names, with their parents, spouses, children, siblings and verses, for family trees (`st person`, family trees in answers); corrections in `data/genealogy.yaml` | support files, not a work |
| `audio/` | Recorded readings for the Bible reader's Listen button: `bsb_souer/`, Bob Souer's reading of the BSB from OpenBible.com, one MP3 per chapter (so far John) | support files, not a work |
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

Not on CCEL as text: Kuyper's *Lectures on Calvinism*, Spurgeon's *Treasury of David* and
Ursinus on the Heidelberg Catechism (CCEL has only page images); Warfield, Machen, A. A. Hodge,
Shaw, Ridgeley, Fisher, Witsius, Bannerman, Keil & Delitzsch, Dabney and Shedd (not on CCEL at
all). They are public domain and could come from archive.org or Project Gutenberg later.
For biblical background (added 2026-12-02), not usable yet: the *International Standard Bible
Encyclopedia* (1915) and George Adam Smith's *Historical Geography of the Holy Land* (1894) are
public domain but exist only as archive.org scans (OCR) or on third-party websites; Edersheim's
*Bible History: Old Testament* only as unverified third-party transcriptions. Worth adding if a
clean text turns up (Project Gutenberg may have the Smith).

Luther's *Bondage of the Will* on CCEL is Atherton's 1931 revision of Cole, under US copyright
until 1 January 2027.

Spurgeon's *Treasury of David* and Pusey's *Minor Prophets* are on CCEL only as page images
(no text), so they wait for the scan importer.

`sources/ccel_titles.yaml` lists every book on CCEL, marked with the work that holds it when the
library has one: the place to look for the next book to add (`uv run python -m st.ccel_titles`
re-marks it; `--refresh` downloads CCEL's index again).

## Adding a CCEL book

Add an entry to `catalog.yaml` (display name, author, title, year, tradition, tags, licence) with
the file's path, URL and SHA-256, naming the file `Author_Title.xml`. Add a line to `registry()` in
`src/st/ingest/run.py` using `_ccel(id, author, title, year, tradition, category, short,
levels=[…])`. Then run `uv run st fetch && uv run st ingest <id> && uv run st index`.
