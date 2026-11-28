# Bibles

Public-domain Bibles that study mode uses to look up and check Scripture. `st index` loads them
into `data/theology.db`. Use them with `st verse`, `st bible-search` and `st bibles`.

The JSON files come from [scrollmapper/bible_databases](https://github.com/scrollmapper/bible_databases)
(`formats/json/`), downloaded 2026-11-27. The repository is MIT-licensed. The other folders come
from [eBible.org](https://ebible.org/Scriptures/) in VPL format (one verse per line), downloaded
2026-11-28. Each folder keeps eBible's `_about.htm` with the source and licence. Every text here is
public domain except the SBLGNT, which is CC BY 4.0 (see below).

| File | Version | Why it is here |
|---|---|---|
| `King-James-Version_1769.json` (`kjv`) | King James (Authorized) Version, 1769 text | Hodge and Boyce quote it |
| `American-Standard-Version_1901.json` (`asv`) | American Standard Version, 1901 | The American edition of the 1881–85 Revised Version. It is close to Strong's "Rev. Vers." and is probably Berkhof's usual text. |
| `Berean-Standard-Bible.json` (`bsb`) | Berean Standard Bible (public domain since 2023) | A modern translation for reading |
| `Statenvertaling_1637.json` (`svv`) | Statenvertaling, Dutch States Bible (1637) | Bavinck's Bible |
| `Greek-New-Testament_Textus-Receptus.json` (`tr`) | Greek NT, Textus Receptus (1550/1894), unaccented | The authors argue from the Greek |
| `Hebrew-Old-Testament_Westminster-Leningrad-Codex.json` (`wlc`) | Hebrew OT, Westminster Leningrad Codex | The authors argue from the Hebrew. Uses Hebrew verse numbering. |
| `English-Revised-Version_1885/` (`rv`) | English Revised Version (1885; 1895 edition) | Strong's "Rev. Vers." itself; the ASV is only its American cousin |
| `Geneva-Bible_1599/` (`geneva`) | Geneva Bible (1599) | The Bible of the Reformers, the Puritans and the Scots before the KJV |
| `World-English-Bible/` (`web`) | World English Bible | A second modern public-domain translation |
| `Greek-New-Testament_SBL-Edition_2010/` (`sblgnt`) | Greek NT, SBL Edition (2010), a critical text | Compare it with the TR where an author argues over a variant (e.g. John 1:18, "Son" or "God") |
| `Septuagint_Greek_Brenton/` (`lxx`) | Septuagint, Greek OT (Brenton's text) | Hodge, Strong and Easton cite "the LXX", and the NT often quotes it |
| `Septuagint_English_Brenton_1844/` (`lxx_en`) | Brenton's English Septuagint (1844) | Reading the LXX in English |

**Septuagint numbering.** The LXX numbers most Psalms one lower than English Bibles: LXX Ps 22 is
English Ps 23. Pss 9–10 and 114–115 are joined, and 116 and 147 are split. `st verse` takes an
English Psalm reference and converts it, noting the LXX number. Verse numbers inside a Psalm can
still be offset, because the LXX counts the title as verse 1. Jeremiah's chapters are also ordered
differently in the LXX; that is not converted. Deuterocanonical books in these files are left out.

**SBLGNT licence:** *The Greek New Testament: SBL Edition*, copyright © 2010 Society of Biblical
Literature and Logos Bible Software, CC BY 4.0. `st` strips the edition's critical-apparatus
symbols (⸀ ⸂ ⸃ …) from the text and changes nothing else.

Grudem quotes the RSV by default, and the NASB and NIV where marked. All three are under
copyright, so they are not included. When Grudem's wording matters, quote it from Grudem.

To add a version, add a `kind: bible` entry to `catalog.yaml` and its ID to `_ORDER` in
`src/st/bible.py`, then run `uv run st fetch && uv run st index`. The
version can be another scrollmapper JSON file, or an eBible VPL download: unzip
`https://ebible.org/Scriptures/<id>_vpl.zip` and keep `<id>_vpl.txt` and `<id>_about.htm` in
a readable folder (`Name_Year/`). eBible's `translations.csv` lists every translation and says whether it may be
redistributed.

More Bibles available here:
https://ebible.org/find/