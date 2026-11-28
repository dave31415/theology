"""C. H. Spurgeon's sermons (New Park Street and Metropolitan Tabernacle Pulpit), from the
spurgeongems.org PDFs: one PDF per sermon, texts/sermons/spurgeon_mtp/chsN.pdf.

Each PDF's first page carries the title, "NO. N", the delivery line ("DELIVERED ON LORD'S-DAY
MORNING, JULY 16, 1871 ...") and the text with its reference; the footer names the volume.
Pages 2+ carry a running header (page number, short title, "Sermon #N") and footer ("Volume 17",
page number). The sermon ends with "PORTION OF SCRIPTURE READ BEFORE SERMON—..." and the site's
editorial note ("Taken from The Metropolitan Tabernacle Pulpit ..."), which is dropped.

Tree: Volume › Sermon › Division. Divisions are Spurgeon's own heads: paragraphs opening
"I.", "II.", ... in sequence. The sermon node holds the header and introduction.
Pages are PDF pages within each sermon's file; the printed volume pagination isn't carried.
"""

from __future__ import annotations

import re
from pathlib import Path

from st.bible import parse as parse_ref
from st.ingest.pdf import finish, normalize, page_texts
from st.model import Node, Work, roman_to_int

DIR = Path("sermons") / "spurgeon_mtp"

SERMON_TAG = re.compile(r"^Sermon\s*#\s*(\d+)\w*$", re.I)
VOLUME = re.compile(r"^Volume\s+(\d+)$", re.I)
NUMBER = re.compile(r"^NO\.\s*(\d+)\w*\.?$")
EDITORIAL = re.compile(r"^Taken from The (?:Metropolitan Tabernacle|New Park Street) Pulpit", re.I)
END_MATTER = re.compile(r"^(PORTION[S]? OF SCRIPTURE READ|HYMNS? FROM|EXPOSITION BY)", re.I)
HEAD = re.compile(r"^([IVXL]+)\.\s+(.*)", re.S)
HEAD_LINE = re.compile(r"^[IVXL]+\.\s+\S")
CAPS_RUN = re.compile(r"[A-Z][A-Z’'\-]+(?:[\s,;—]+[A-Z][A-Z’'\-]*)*[?!]?(?![a-z])")
SMALL = {"of", "the", "and", "in", "to", "a", "an", "or", "for", "on", "with", "by", "as", "at",
         "from", "into", "unto", "upon", "nor", "but"}


def tidy_title(s: str) -> str:
    """'“BREAD ENOUGH AND TO SPARE”' -> '“Bread Enough and to Spare”'. Mixed case is left alone."""
    s = " ".join(s.split()).strip().rstrip(".")
    if not s.isupper():
        return s
    first = True

    def word(m: re.Match) -> str:
        nonlocal first
        w = m.group(0).lower()
        out = w if (not first and w in SMALL) else w[:1].upper() + w[1:]
        first = False
        return out
    return re.sub(r"[A-Za-z][A-Za-z’']*", word, s.lower())


def _is_marker(line: str) -> bool:
    s = line.strip()
    return s.isdigit() or bool(SERMON_TAG.match(s)) or bool(VOLUME.match(s)) \
        or s.lower() == "metropolitan tabernacle pulpit" or s.lower() == "new park street pulpit"


def _strip_page(text: str) -> list[str]:
    """Drop the running header (up to and including the second marker line among the first
    four non-blank lines) and trailing footer lines (page number, 'Volume N')."""
    lines = [l.rstrip() for l in text.split("\n")]
    idx = [i for i, l in enumerate(lines) if l.strip()]
    top = idx[:4]
    marks = [i for i in top if _is_marker(lines[i])]
    if len(marks) >= 2:
        lines = lines[marks[-1] + 1:]
    elif marks and marks[0] == top[0]:
        lines = lines[marks[0] + 1:]
    while lines and (not lines[-1].strip() or _is_marker(lines[-1])):
        lines.pop()
    return lines


def _is_ref(line: str) -> bool:
    s = line.strip().rstrip(".")
    if not s or len(s) > 40 or s[0] in "“\"(":
        return False
    try:
        return bool(parse_ref(s))
    except ValueError:
        return False


def _header(lines: list[str]) -> tuple[dict, list[str]]:
    """Parse the first page's header. Returns (meta, remaining lines)."""
    nonblank = [l.strip() for l in lines if l.strip()]
    meta = {"title": "", "number": None, "delivery": "", "text": "", "ref": "", "note": ""}
    i = 0
    title = []
    while i < len(nonblank) and not NUMBER.match(nonblank[i]):
        title.append(nonblank[i])
        i += 1
    if i == len(nonblank):
        raise ValueError("no 'NO. N' line in the header")
    meta["number"] = int(NUMBER.match(nonblank[i]).group(1))
    meta["title"] = re.sub(r",?\s+Or\s+", ", or ", tidy_title(" ".join(title)))
    i += 1
    if i < len(nonblank) and nonblank[i].upper() == "A SERMON":
        i += 1
    delivery = []
    while i < len(nonblank) and nonblank[i][0] not in "“\"" and i < 14:
        delivery.append(nonblank[i])
        i += 1
    # text: from the opening quote to the reference line
    j = i
    while j < len(nonblank) and j < i + 30 and not _is_ref(nonblank[j]):
        j += 1
    if j < len(nonblank) and _is_ref(nonblank[j]) and i < len(nonblank) and nonblank[i][0] in "“\"":
        meta["text"] = " ".join(nonblank[i:j])
        meta["ref"] = nonblank[j].rstrip(".")
        i = j + 1
    elif not delivery:
        raise ValueError("header not recognised")
    meta["delivery"] = tidy_title(" ".join(delivery).replace(",", " ,")).replace(" ,", ",")
    if i < len(nonblank) and nonblank[i].startswith("("):
        k = i
        while k < len(nonblank) and not nonblank[k].rstrip().endswith(")"):
            k += 1
        meta["note"] = " ".join(nonblank[i:k + 1])
        i = k + 1
    # hand back the rest, keeping blank lines for paragraphing
    rest_start = nonblank[i] if i < len(nonblank) else None
    pos = next((n for n, l in enumerate(lines) if rest_start is not None and l.strip() == rest_start
                and n >= i), len(lines))
    return meta, lines[pos:]


def _delivery_sentence(d: str) -> str:
    d = re.sub(r"\bBy C\. H\. Spurgeon,?\s*", "by C. H. Spurgeon ", d, flags=re.I)
    d = re.sub(r"\bLord’s-Day\b", "Lord’s-day", d)
    d = re.sub(r"\b(Morning|Evening|Afternoon)\b", lambda m: m.group(1).lower(), d)
    d = " ".join(d.split()).rstrip(",")
    return d[:1].upper() + d[1:] + "."


def _division_title(para: str) -> str:
    """Spurgeon marks each head by setting its key phrase in capitals ("let us consider THE
    CAUSES OF THIS UNBELIEF"). Use the sentence holding that phrase when it is short, else the
    phrase alone; with no capitals, the opening sentence or words."""
    body = HEAD.match(para).group(2).strip()
    sentences = re.findall(r".+?(?:[.?!](?=\s|$)|$)", body)[:3]
    for sent in sentences:
        sent = sent.strip()
        caps = next((c for c in CAPS_RUN.finditer(sent) if len(c.group(0).replace(" ", "")) >= 5), None)
        if caps is None:
            continue
        if sent.isupper() or caps.group(0).strip(" ,;—?!.") == sent.strip(" ,;—?!."):
            return tidy_title(sent.rstrip("."))
        if len(sent.split()) <= 18:
            return sent.rstrip(".")
        return tidy_title(caps.group(0).strip(" ,;—"))
    first = sentences[0].strip() if sentences else body
    if len(first.split()) <= 16:
        return first.rstrip(".")
    words = first.split()
    return " ".join(words[:12]).rstrip(",;:") + "…"


def sermon(path: Path) -> tuple[int, Node]:
    """(volume, sermon node) for one PDF."""
    pages = [normalize(t) for t in page_texts(path)]
    first = pages[0].split("\n")
    vol = next((int(VOLUME.match(l.strip()).group(1)) for p in pages for l in p.split("\n")
                if VOLUME.match(l.strip())), None)
    if vol is None:
        raise ValueError(f"{path.name}: no 'Volume N' footer")
    meta, body0 = _header(_strip_page(pages[0]))
    raw = list(body0)
    for p, t in enumerate(pages[1:], 2):
        raw += [f"\n<!-- p.{p} -->\n"] + _strip_page(t)
    # drop the site's editorial note; keep the Scripture-reading line as a closing note
    out, end_notes = [], []
    for l in raw:
        s = l.strip()
        if EDITORIAL.match(s):
            break
        if END_MATTER.match(s):
            end_notes.append(s)
            continue
        if end_notes and s and not s.startswith("<!--"):
            end_notes[-1] += " " + s           # wrapped end-matter line
            continue
        if HEAD_LINE.match(s):
            out.append("")                     # a head always starts a paragraph
        out.append(l)
    text = finish("\n".join(out))

    sid = f"spurgeon_mtp.v{vol}.s{meta['number']}"
    title = meta["title"] + (f" ({meta['ref']})" if meta["ref"] else "")
    node = Node(id=sid, level="Sermon", number=f"No. {meta['number']}", title=title,
                page_start="1", page_end=str(len(pages)))
    head = [f"*{_delivery_sentence(meta['delivery'])}*"] if meta["delivery"] else []
    if meta["text"]:
        head.append(f"> {meta['text']} — {meta['ref']}")
    if meta["note"]:
        head.append(meta["note"])

    # split into Spurgeon's numbered heads (I., II., ... in sequence)
    paras = re.split(r"\n\s*\n", text)
    parts: list[list[str]] = [head]
    page = "1"
    starts = []
    expect = 1
    for para in paras:
        m = HEAD.match(para)
        if m and roman_to_int(m.group(1)) == expect:
            parts.append([])
            starts.append((m.group(1), _division_title(para), page))
            expect += 1
        parts[-1].append(para)
        for pm in re.finditer(r"<!-- p\.(\S+?) -->", para):
            page = pm.group(1)
    tail = [tidy_title(n.split("—", 1)[0]) + ": " + tidy_title(n.split("—", 1)[1])
            if "—" in n else n for n in end_notes]
    if tail:
        parts[-1].append("\n\n".join(f"*{t}.*" for t in tail))
    node.text = "\n\n".join(parts[0]).strip()
    for k, ((num, dtitle, pg), body) in enumerate(zip(starts, parts[1:])):
        nxt = starts[k + 1][2] if k + 1 < len(starts) else node.page_end
        node.children.append(Node(id=f"{sid}.{num.lower()}", level="Division", number=num, title=dtitle,
                                  text="\n\n".join(body).strip(), page_start=pg, page_end=nxt))
    return vol, node


def _file_key(p: Path) -> tuple[int, str]:
    m = re.match(r"chs(\d+)", p.stem)
    return (int(m.group(1)) if m else 10**6, p.stem)


def build(texts_dir: Path) -> Work:
    d = texts_dir / DIR
    files = sorted(d.glob("chs*.pdf"), key=_file_key)
    if not files:
        raise FileNotFoundError(d)
    root = Node(id="spurgeon_mtp", level="Work", title="The Metropolitan Tabernacle Pulpit")
    vols: dict[int, Node] = {}
    problems = []
    for f in files:
        try:
            vol, s = sermon(f)
        except ValueError as e:
            problems.append(f"{f.name}: {e}")
            continue
        if vol not in vols:
            vols[vol] = Node(id=f"spurgeon_mtp.v{vol}", level="Volume", number=f"Vol. {vol}", title="")
        vols[vol].children.append(s)
    for v in sorted(vols):
        node = vols[v]
        node.page_start, node.page_end = None, None
        root.children.append(node)
    if problems:
        print("spurgeon_mtp: skipped " + "; ".join(problems[:10]))
    return Work(
        id="spurgeon_mtp", author="C. H. Spurgeon",
        title="The New Park Street and Metropolitan Tabernacle Pulpit", year=1855,
        tradition="Reformed Baptist", levels=["Volume", "Sermon", "Division"], file_level="Sermon",
        root=root, category="sermons", short="MTP",
        page_note="Pages are pages of each sermon's spurgeongems.org PDF (lightly edited text: spelling, "
                  "punctuation, deity pronouns); the printed volume pagination isn't carried. "
                  "Cite by volume and sermon number.",
    )
