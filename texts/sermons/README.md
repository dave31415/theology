# Sermons

## `spurgeon_mtp/`: C. H. Spurgeon, *The Metropolitan Tabernacle Pulpit*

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
- **In the library:** volume 17 (1871), Nos. 968–1027. Ingest finds each sermon's volume
  from its PDF footer, so adding a volume means adding its files to `sources/spurgeon_mtp.yaml`, then
  `st fetch && st ingest spurgeon_mtp && st index`. The `word-docs/Vol{N}Pt{M}/` folders on the
  site show which sermon numbers belong to each volume.
- **Dropped at ingest:** running headers and footers, and the site's closing editorial note.
  Kept: Spurgeon's own notes and letters printed with the sermons, and the "Portion of
  Scripture read before sermon" line.
- **Not handled yet** (other volumes): split files (`chs1451A/B`), combined files
  (`chs141-142`), prefaces (`chspN`) and other non-sermon files (`chstopN`, `chsolive1`).
