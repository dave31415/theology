# Confessions and creeds

`st ingest` reads these sources and writes them to `data/books/confessions/<id>/`.

| ID | Document | Source | Cited as |
|---|---|---|---|
| `wcf` | **Westminster Confession of Faith**, PCA text | `westminster_pca/` | WCF 11.1 |
| `creeds` | Apostles', Nicene (381), Athanasian; Definition of Chalcedon (451) | `compendium/` | The Nicene Creed (381) |
| `belgic` | Belgic Confession (1561) | `compendium/` | BC Art. 22 |
| `dort` | Canons of Dort (1619), Heads I, II, III/IV, V with Rejections of Errors | `compendium/` | Dort I.7; Dort I, Rej. 3 |
| `scots` | Scots Confession (1560) | `compendium/` | Scots Conf. ch. 11 |
| `helvetic2` | Second Helvetic Confession (1566) | `compendium/` | 2nd Helv. ch. 15 |
| `art39` | Thirty-Nine Articles (1571) | `compendium/` | 39 Articles, Art. XI |
| `savoy` | Savoy Declaration (1658), Congregational | `compendium/` | Savoy 11.1 |
| `lbcf` | Second London Baptist Confession (1689) | `compendium/` | LBCF 11.1 |

## `westminster_pca/`: the PCA's own text

These files come from the PCA Administrative Committee
(<https://www.pcaac.org/bco/westminster-confession/>) and were downloaded on 2026-11-27.
- `Westminster-Confession_PCA_Scripture-Proofs_2022.pdf`: the Confession with Scripture proofs
  (the PCA's `WCFScripureProofs2022.pdf`).
- `Westminster-Confession_PCA_Preface.pdf`: the front matter (the PCA's `WCFPreface.pdf`).

According to the front matter, this is the Confession "as adopted by the Presbyterian Church in
America", with proof texts. It was originally prepared by the Orthodox Presbyterian Church, and
the proof-text edition is © 2005, 2007 by the OPC. It is kept here for personal study.

This text includes the **American revisions** and the PCA's amendments. It differs from the 1646
original in these places, which were checked against the 1646 text word for word:
- **20.4:** "and by the power of the civil magistrate" is removed.
- **22.3:** the clause making it a sin to refuse a lawful oath is removed.
- **23.3:** rewritten. The magistrate protects the church "without giving the preference to any
  denomination".
- **24.4:** the clause about marrying a wife's kindred is removed.
- **25.6:** "that Antichrist, that man of sin…" is removed.
- **Chapter 31:** synods are called by church officers, not magistrates. The 1646 31.2 is removed,
  so the chapter has four sections.

`src/st/ingest/confessional/westminster.py` parses the PDF. Footnote letters become proof-text
footnotes, and only the references are kept (the PDF prints the verses in full, KJV). The verse
text can be looked up with `st verse`.

## `compendium/`: Reformed Standards compendium

These are YAML files from <https://github.com/reformed-standards/compendium> (`data/`),
licensed Apache-2.0 (see `LICENSE`) and downloaded on 2026-11-27. The translations are the older
public-domain ones (e.g. the Belgic: "We all believe with the heart…").

**Note:** the Apostles' Creed here is the modern ecumenical (ELLC) wording, which says "he
descended to the dead". The traditional form ("He descended into hell", "Holy Ghost") is quoted in
Heidelberg Q. 23.

Not included yet: the Westminster Form of Government and Directory for Worship (the compendium has
them), the PCA *Book of Church Order*, and the Second Helvetic in a modern translation.
