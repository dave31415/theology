# Catechisms

`st ingest` reads these sources and writes them to `data/books/catechisms/<id>/`, one Markdown
file per catechism.

| ID | Catechism | Source | Cited as |
|---|---|---|---|
| `wsc` | **Westminster Shorter Catechism**, PCA text | `westminster_pca/` | WSC Q. 33 |
| `wlc` | **Westminster Larger Catechism**, PCA text | `westminster_pca/` | WLC Q. 109 |
| `hc` | Heidelberg Catechism (1563), 52 Lord's Days | `compendium/` | HC Q. 60 (LD 23) |
| `cyc` | Catechism for Young Children (Engles, 1840) | `compendium/` | CYC Q. 57 |

## `westminster_pca/`: the PCA's own text

These files come from the PCA Administrative Committee
(<https://www.pcaac.org/bco/westminster-confession/>) and were downloaded on 2026-11-27:
- `Westminster-Shorter-Catechism_PCA_Scripture-Proofs.pdf` (the PCA's `ShorterCatechismwithScriptureProofs.pdf`);
- `Westminster-Larger-Catechism_PCA_Scripture-Proofs_Part-1.pdf` (Q. 1–115; the PCA's `LargerCatechismwithScriptureProofs1.pdf`);
- `Westminster-Larger-Catechism_PCA_Scripture-Proofs_Part-2.pdf` (Q. 113–196; the PCA's `03-LCLayout2.pdf`). The two parts overlap, and the importer keeps the fuller copy of
  each question.

The proof-text edition is © 2005, 2007 by the Orthodox Presbyterian Church and republished by
the PCA. It is kept here for personal study.

Checked word for word against the 1647 text:
- **WSC:** identical to 1647.
- **WLC:** differs only at **Q. 109**, where "tolerating a false religion" is removed (an American
  revision).

The proof texts are the PCA/OPC ones, with references only; look the verses up with `st verse`.

## `compendium/`: Reformed Standards compendium

These are YAML files from <https://github.com/reformed-standards/compendium>, licensed Apache-2.0
(see `LICENSE`) and downloaded on 2026-11-27. The Heidelberg Catechism is the older
public-domain translation ("What is thy only comfort in life and death?").

Not included, because they are under copyright: the *First Catechism* (Great Commission
Publications), the *New City Catechism*, and the modern CRC/URC translation of the Heidelberg.
