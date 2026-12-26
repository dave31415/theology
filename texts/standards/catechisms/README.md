# Catechisms

`st ingest` reads these sources and writes them to `data/books/catechisms/<id>/`, one Markdown
file per catechism.

| ID | Catechism | Source | Cited as |
|---|---|---|---|
| `wsc` | **Westminster Shorter Catechism**, American text | `creeds_json/`, with `data/westminster-american.yaml` | WSC Q. 33 |
| `wlc` | **Westminster Larger Catechism**, American text | `creeds_json/`, with `data/westminster-american.yaml` | WLC Q. 109 |
| `hc` | Heidelberg Catechism (1563), 52 Lord's Days | `compendium/` | HC Q. 60 (LD 23) |
| `cyc` | Catechism for Young Children (Engles, 1840) | `compendium/` | CYC Q. 57 |

## `creeds_json/`: the 1647 texts, and the American texts made from them

From <https://github.com/NonlinearFruit/Creeds.json> (Unlicense): the catechisms of 1647, kept as `wsc1647` and
`wlc1647` for comparison. `wsc` and `wlc`, the **American text**, are made from them with the changes in
`data/westminster-american.yaml`: single words, and in the **WLC Q. 109**, where "tolerating a false
religion" is removed. The Larger Catechism's proof texts are those of 1647; the 1647 copy of the Shorter
has none, so its come from an American printing of 1896. The PDFs used until 2026-12-26
are under copyright and are no longer used.

## `compendium/`: Reformed Standards compendium

These are YAML files from <https://github.com/reformed-standards/compendium>, licensed Apache-2.0
(see `LICENSE`) and downloaded on 2026-11-27. The Heidelberg Catechism is the older
public-domain translation ("What is thy only comfort in life and death?").

Not included, because they are under copyright: the *First Catechism* (Great Commission
Publications), the *New City Catechism*, and the modern CRC/URC translation of the Heidelberg.
