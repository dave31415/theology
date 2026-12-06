---
name: research-question
description: Thorough lookup of a question across the whole library (standards, theology and the specialist shelves). Use when asked to compare authors, asked for "more" or "in detail", or when a brief answer would need more than a couple of sources.
---

# Research a question across the library

1. **Classify the question.** Use the "Which shelf leads" table in CLAUDE.md: doctrine,
   apologetics ("Is it true?"), the meaning of a passage, the Christian life, ministry or
   worship, church history, or biblical background (history, geography, customs and
   archaeology). That decides which shelf you read first.
2. **Translate it** into each era's vocabulary. List 3–6 search phrasings:
   - the technical locus name, e.g. "immutability";
   - older wording, e.g. "repentance of God";
   - key terms, e.g. "anthropopathic".
3. **Sweep the whole library:** `uv run st search "<phrasing>" -c all -k 1` for the two best
   phrasings. Note every work that comes up on the leading shelf. Those are not optional.
4. **Search each shelf in depth**, in this order:
   - **The standards:** `uv run st search "<phrasing>" -w wcf,wlc,wsc`, then `-c standards -k 1`
     for the other confessions.
   - **The leading shelf** (`-c apologetics`, `-c practical`, `-c commentaries`, …), with
     `-k 3`.
   - **Theology:** `-c theology -k 2`. If an author has no good hit, open their outline
     (`uv run st toc <work> -d 2`) and narrow down with `--within <node>`. Usual places: Hodge
     vol1 Theology Proper, vol2 Anthropology, vol3 Soteriology and Eschatology; Strong Parts
     IV–VIII; Berkhof Parts One–Six; Grudem Parts 1–7; Calvin *Inst.* Books 1–4.
   - **Key Scripture:** `uv run st verse` for the texts the sources lean on, and
     `-c commentaries` on those texts.
5. **Read.**
   - Read the best 1–2 sections per relevant work with `uv run st read <node>`.
   - For a long lecture or chapter, use `uv run st find "<phrase or words>" -i <node>` to reach
     the right paragraphs. Never skip a relevant hit because it is long, and never `grep`.
   - Check what each author *affirms* against the views he reports and refutes.
   - For Bavinck, prefer `bavinck_revelation` (his own text) over `bavinck` (a modern rendering).
6. **Write** the expanded format from CLAUDE.md:
   - Summary;
   - By source, grouped by shelf: standards, theology, then the other shelves ("not addressed"
     where a relevant work is silent);
   - Agreements and differences, including differences of method;
   - Read further (as `st sources` bullets);
   - Beyond your library: required when the books are silent or thin (CLAUDE.md rule 2),
     otherwise only if something useful remains.

   Cite everything, and copy quotes exactly from `st` output.
7. **Reflect.** Log an entry with `uv run st log-improvement` if any of these happened:
   - it took more than ~12 `st` calls;
   - a relevant work was hard to reach;
   - you wanted a tool `st` doesn't have.
