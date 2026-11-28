# Sermons

## `Spurgeon_Metropolitan-Tabernacle-Pulpit/`: C. H. Spurgeon, *The New Park Street and Metropolitan Tabernacle Pulpit*

- **Source:** https://www.spurgeongems.org/sermon/, one PDF per sermon (`chsN.pdf`), maintained
  by Chapel Library (Mt Zion Bible Church, Pensacola). Listed under `collections:` in
  `sources/spurgeon_mtp.yaml` (referenced from `catalog.yaml`); `uv run st fetch` downloads them one second apart.
- **Terms** (spurgeongems.org/about-us): free use provided you don't charge for the material,
  don't change the content, and credit Spurgeon and www.spurgeongems.org. This library is private
  study and doesn't redistribute the files (`texts/` is not in git).
- **Edition:** each PDF's closing note says only necessary changes were made: spelling, some
  punctuation, capitalised pronouns for God, minimal updating of a few archaic words; unabridged.
  The site is proofreading the PDFs back to the originals, so files change upstream and
  `st fetch` will report them as changed.
- **In the library:** all 63 volumes (1855–1917): 3,557 sermons, about 24.9M words. Volumes
  1–6 are *The New Park Street Pulpit*. Ingest finds each sermon's volume from its PDF footer;
  the two PDFs without one (Nos. 774, 1475) take the volume of the sermons numbered around them.
- **IDs:** `spurgeon_mtp.v<vol>.s<no>[letter]`, e.g. `spurgeon_mtp.v25.s1451a` for No. 1451A. A
  file holding two numbers (`chs141-142.pdf`) becomes one sermon, labelled "Nos. 141–142".
- **Dropped at ingest:** running headers and footers, and the site's closing editorial note.
  Kept: Spurgeon's own notes and letters printed with the sermons, and the "Portion of
  Scripture read before sermon" line.
- **Not ingested** (29 of the 3,586 files): volume prefaces and front matter (`chs0`, `chs001`,
  `chs2P`, …); duplicate or alternate copies (`chs 566.pdf`, `chs221-A.pdf`, `chs388-A/B.pdf`,
  `chs30 E.pdf`, listed in `SKIP` in `src/st/ingest/spurgeon.py`); and addresses by other
  preachers printed in the volumes, such as the 1861 Tabernacle opening services (Nos. 370, 378,
  381, 386–390). The site's topical indexes (`chstopN`) and a few extras (`chsolive1`, `chsof7`)
  are not downloaded. Worth adding later: "A Defense of Calvinism" (`chs002.pdf`, from the
  *Autobiography*).
- **Known small glitches:** a few unusual headers give an odd title or delivery line (e.g. No. 268,
  a stone-laying ceremony; No. 249). Services and meetings (watch-night, fast-day, the opening
  meetings of 1861) are kept, and some include speeches by others.
