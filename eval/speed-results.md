# Speed experiments, 2026-12-22

Three questions (justification; does God change his mind; Romans 8:28), each asked in a fresh
reader's chat under each set-up (`eval/speed.py`, `eval/speed.yaml`), on the dev server (2 CPUs).

## Clean timings (one chat at a time; median of 3 questions; range)

| Set-up | Total | First words of the answer | Cost (first-question price) | Blind grade /10 |
|---|---|---|---|---|
| Opus 5.6 | 32 s (22–32, one 158) | 23 s | $0.41–0.49 | 8.8 |
| Opus 5.5 | 26 s (20–37) | 17 s | $0.34–0.47 | 7.7 |
| Opus 5.5, fast mode | 16 s (13–20) | 12 s | $0.80–0.85 | 7.5 |
| Opus 5.5, effort medium | 29 s (25–32) | 22 s | as Opus 5.5 | not graded |
| Opus 5.5, effort low | 14 s (12–20) | 11 s | $0.09–0.11 | 6.5 |
| Sonnet 5.6 | 18 s (15–28) | 15 s | $0.19–0.27 | 8.5 |
| Sonnet 5.6, effort low | (first batch only) 16–58 s | | $0.10–0.17 | 8.2 |
| Haiku 5.5 | (first batch only) 33–62 s | | $0.01–0.02 | 5.2 |
| Fable 5.2 (this machine's default) | (first batch only) 28–137 s | | $0.77–1.00 | 7.7 |
| Opus 5.6 + "send lookups together" prompt | (first batch only) 26–40 s | | $0.42–0.56 | 8.7 |

- Costs are from the first batch, where each chat paid to cache its prompt; the clean batch's
  were lower only because the prompt was already cached. Grades are from the first batch: one
  blind grader, one answer per cell, so differences under about 1 point are noise.
- The first batch ran three chats at once, which made lookups 3–5 times slower on 2 CPUs, so
  its totals are not comparable with the clean ones.
- Quotations checked against the library (`eval/speed_quotes.py`): all found for every set-up
  except Haiku (20 of 22) and Opus 5.5 fast (37 of 38, a quotation across a chunk boundary).
- Output speed on long replies: Opus 5.5 123 tokens/s, fast mode 329, Opus 5.6 158, Sonnet 5.6 192.
- Starting the chat's process: 0.6 s. Wait before each reply starts: 0.6 s. The Stop hook: 1 s.
- Through a real Theo server (owner's chat, Opus 5.5): 32, 37 and 44 s.

## What else was found

- **Connectors.** On a machine signed in to claude.ai, every chat loaded 288 connector tools:
  395,000 tokens of prompt against 32,000, and $7 for one answer on Fable. Fixed in
  `theo.chat.options` (`strict_mcp_config`, `ENABLE_CLAUDEAI_MCP_SERVERS=false`).
- **`st find … -i all`** read every paragraph of the library: 50–66 s each time, and it held up
  the lookups sent with it (one answer took 158 s). Now SQLite first picks the sections that
  contain the words: 3–6 s, the same results on 3 searches. Not yet covered: a word broken by a
  page marker in the middle would be missed.
- **The first sweep** (`st search -c all --rerank`, `st topic` on a topic not yet cached) takes
  3–8 s on an idle machine and 15–35 s when three chats run at once.
- **No lookup service** (terminal `st` without `st server`): one `st search` took 69 s.
- The model is whatever Claude Code defaults to for the account (`config.MODEL = None`): here
  Fable 5.2, the dearest and slowest set-up tested.
- The "send lookups together" prompt did not cut the rounds (4 against 4): the models already
  send several lookups in one message.

## The server (read 2026-12-22: `theo costs --days 30`, `answer_times`, `usage.db`)

- Opus 5.5. The last 25 answers: median 69 s. The 15 with under 25 s of lookups: median 41 s
  (14–105). The 10 with 38–220 s of lookups: 66–266 s.
- Seven of those ten used `st search --rerank` or `st topic`. Each sends a few hundred passages
  to Jev, one request each, with no time limit of ours (the SDK allows each request 10 s, three
  times). On a normal day the judging takes 2–3 s (measured here on two new questions).
- `st find -i all` takes 110 s there; 5 of 91 logged answers used it.
- "model" seconds in `answer_times` were a running total for the chat (Claude Code's
  `duration_api_ms`), so the speed table overstated the model's share for later questions.

## What the branch changes

- Judging stops after 10 s in all (`st.rerank.JUDGE_SECONDS`), 4 s a request: what was not judged
  keeps its search order (`st search --rerank`) or is left out with a note (`st topic`).
- Each lookup's seconds are kept (`usage.db`, `calls.seconds`), and `theo usage` lists the slow ones.
- An answer's model seconds are its own.
