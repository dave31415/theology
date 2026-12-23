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

## After the first deploy, 2026-12-23

- Four real answers took 34, 51, 61 and 66 s (Opus 5.5); the model was about 3/4 of it.
- **Topics.** The first `st topic` on a topic took 13-14 s there. `theo prepare-topics` works out all
  82 ahead, for the owner and for readers: a prepared one takes 0.25 s. A topic Jev has not seen
  needs 600 judgments, about 440,000 tokens; all of them, about 36M tokens or $1.50 at the published
  $0.042 a million (from secondary sources).
- **An oversized passage.** One chunk of 223,000 characters (Fisher's *Marrow*, footnotes) was refused
  by Jev every time, so `st topic justification` never counted as complete and was worked out again
  every half hour. At most 20,000 characters of a passage are now sent.
- **Refused commands.** 31 of the last 278 lookups on the server broke Theo's rules (`grep` after a
  pipe, `$`, loops), and each cost another round. With the rules stated in study/CLAUDE.md: 0 of 24
  on four questions, against 3 of 24 before; median 44 s against 48 s, which is within noise.

## The model test, 2026-12-23: Theo moves from Opus 5.5 to Sonnet 5.6

Questions 3-10 of `eval/speed.yaml`, one answer each in a fresh reader's chat, one at a time, the
models taking turns to go first, with the likely topics prepared as on the server. Ten questions
were planned; the run stopped at its $12 limit (`--max-cost`; $11.20 spent) after eight complete
ones, and a ninth on Sonnet alone. Two blind graders per question (an Opus and a Sonnet model),
who saw the answers as A, B and C in random order.

| Model | Total, median (range) | First words | Cost, mean | Grade: both (Opus, Sonnet grader) |
|---|---|---|---|---|
| Sonnet 5.6 | 32 s (17-47) | 25 s | $0.28 | 8.1 (8.0, 8.2) |
| Opus 5.6 | 37 s (28-53) | 28 s | $0.63 | 8.6 (8.6, 8.6) |
| Opus 5.5 | 42 s (29-48) | 30 s | $0.45 | 7.6 (7.3, 7.9) |

- Mean difference in grade per question, with its standard error: Opus 5.6 over Opus 5.5 1.0
  (0.27); Sonnet 5.6 over Opus 5.5 0.5 (0.27), so "no worse" is the safe reading; Opus 5.6 over
  Sonnet 5.6 0.5 (0.16).
- Quotations: 190 of 195 pieces were found by `eval/speed_quotes.py`. The other five are in the library
  too: footnote marks inside the sentence, or a quotation running over several verses, hid them.
- Not tested: Go deeper, follow-up questions, maps, family trees and timelines. No person graded.
