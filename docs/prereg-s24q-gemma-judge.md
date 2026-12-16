# S24q pre-registration: S24p's check with another judge (gemma3:12b)

Committed and pushed on its own, after the code (`scripts/citation_support_s24q.py`,
`tests/test_s24q.py`, commits `f8daff9` and `f10c987`) and **before any request to gemma3:12b
as this check's judge**. Nothing in this file is a result.

## Why

S24p ([prereg](prereg-s24p-new-answers.md), README "The same check on answers nobody had read,
measured") ran S24o's check, unchanged, on 312 new answers and got **"partial"**: qwen2.5:14b-8k
caught **14 of the 23** answers in the code-made catch set (17 were needed) and flagged 12 of
178 fully correct answers (0.067). Claude's post hoc, non-blind reading found all 23 to be real
wrong-point citations (one borderline), so the misses look like the judge's, not the catch
set's. In the sister repository llm-evalkit (S6t, S6u), on a different task (invented local
facts in 26 answers), gemma3:12b caught far more than qwen2.5:14b (12 to 14 of 26 against 4
to 10), with no false flags on 22 correct answers for either. The question here:

**With gemma3:12b as the judge, and nothing else changed (same check, same prompts, same
answers, same catch set, same rule), does the screen meet S24p's rule?**

## Not blind to the answers: what has been seen, and why it is still worth running

This is **not** a test on unseen data. Everything about the inputs is public: the 312 answers
(`docs/results/new-answers/`), qwen2.5:14b-8k's verdict on every citation
(`docs/results/citation-support-s24p/answers.json`), and Claude's post hoc reading of the
misses and the flags (README; `docs/preregistrations.md`, notes). The author of this file has
seen all of that. What is **unseen** is only gemma3:12b's verdicts: no reply cache or server log
of it judging these prompts exists, the author sent none, and `run` refuses a non-empty cache.

Why it is still worth running:

- **Nothing that decides the outcome can be tuned to the seen data.** The prompts are the
  registered ones byte for byte (S24p's hash `f6ccc5b9…`, checked by `run`), `support.py` is
  S24o's `030a224` (checked by `run`), the catch set and the correct set are made by code from
  the gold annotations (23 and 178, the same answers), and the thresholds are S24p's. The one
  free choice is the judge.
- **The question is about the judge, and only the judge changes.** Holding the answers fixed
  is what makes a difference attributable to the judge: the comparison with S24p is paired,
  answer by answer.

What the seen data does cost: **the judge was chosen after S24p failed**, because of S24p's
failure and of S6t's evidence. A pass here is a second try at the same bar on the same answers,
so it is a reason to test gemma3:12b on answers neither judge has seen, not a replication. The
decision below says so.

## What changes: the judge, and only what follows from it

`scripts/citation_support_s24q.py` adds a study `s24q` to `scripts/citation_support.py` in
memory and runs that file's `plan`, `run` and `summary` steps unchanged. It is S24p's study
with these differences and no others (a test lists them):

- **Judge**: `ollama:gemma3:12b` (Google, Q4_K_M, 11.8B, as pulled; not re-created), in place of
  `ollama:qwen2.5:14b-8k`. Temperature 0, seed 0, at most 512 reply tokens, one request at a
  time, a throwaway "Hi" before each request, as S24p.
- **Server and digest**: the same build, Ollama 0.40.18, and the judge digest
  **`b92b218582c521ba287f38f1d6057dcd3c6cbff036f13cac97b5d861f5e58ec3`**. Registered from the
  model store without starting Ollama: `/api/tags` reports the SHA-256 of the model's manifest
  file, and the same hash of `qwen2.5:14b-8k`'s manifest in the same store is `af304f5c…`, the
  digest S24o's and S24p's runs recorded from the server. `run` refuses any other build or
  digest. (Its refusal message says "not S24o's"; that is inherited text, and the value it
  checks is this one.)
- **Context**: gemma3:12b runs with **4,096 tokens** on this server (no `num_ctx` in its
  parameters; Ollama's default for this PC's 15.9 GiB of VRAM, as S24p's server log shows for
  its answers). So the "uninterpretable" bound is the largest prompt of one request plus 512
  above **4,096** (S24p's was 8,192). S24p's largest prompt was 1,280 tokens by qwen's
  tokenizer; gemma's counts its own. The run must not set `OLLAMA_CONTEXT_LENGTH`. The script
  can't see the context the server loads, and a smaller one would cut prompts silently while the
  reported token counts stay small, so **the context is checked from the server's log** (the
  judge load's `llama_context: n_ctx` line), quoted in `run-log.txt`, and the watchdog line
  voids the run if it is below 4,096 (larger is harmless).
- **Memory gate**: committed memory at most **20.0 GB** before the run (S24p's was 28.0).
  gemma3:12b through Ollama 0.40 added about 11 GB of commit with the prompt cache off (S24p's
  generation, 19.1 → 30.33 GB), so the plan is about 20 + 11 = 31 GB at most; the commit limit
  is about 40 GB. With the cache on it took up to 19 GB (2026-12-11), and 20 + 19 = 39 is where
  the commit watchdog acts, so a server log without "prompt cache is disabled" voids the run.
- **Outputs**: `docs/results/citation-support-s24q/` (`attempts.txt`, `answers.json`,
  `summary.json`), reply cache `data/cache/s24q`. S24o's and S24p's folders are not touched.
- **Guarded inputs**: S24p's list plus `scripts/citation_support_s24q.py` and S24p's
  `answers.json` (the paired comparison reads it).

**Why a separate script and not a new `--study s24q` inside `citation_support.py`**: S24p's
`summary` refuses if `citation_support.py` or `support.py` changed since its run (its own
guard), so any edit there would break S24p's (and change S24o's) behaviour. That file is left
byte for byte as S24p ran it. The new file's `summary` also refuses, before writing anything,
if the new file, `citation_support.py`, `support.py` or S24p's `answers.json` differs from the
run's commit (compared with the working tree, so an uncommitted edit counts), or if S24p's
file doesn't hold the same answers read the same way.

## What stays the same

Everything else in S24p's registration, unchanged: the 312 distinct answers from llama3.1:8b,
gemma3:12b and sailor2:8b; 259 judge requests before re-asks (7 citations of clauses the law
doesn't have are `not_supported` by the check, with no request); the **catch set of 23** (all
tier no-gold, on 15 questions) and the **178 fully correct answers** (on 82 questions); the
run's protocol (every input committed unchanged and pushed, HEAD on `origin/main`, the prompts'
hash, an empty cache, the `started` line pushed before the first request, `answers.json` and
`finished` pushed before anything is summarised, the `watchdog:` line written and pushed before
`answers.json` is opened, crashes explained, a finished run that isn't void final, the log only
growing). `plan` for S24q prints S24p's registered plan (Part 2) exactly (a test checks every
key).

## gemma3:12b's replies

`support.parse` (S24o's, unchanged) reads the reply with llm-evalkit's `read_object`, which
repairs syntax locally (one Markdown code fence or prose around the object, and Python-style
literals such as single quotes or a trailing comma) and re-asks on anything structural (a
missing or unknown verdict, an empty reason, more than one object). gemma3:12b wraps every JSON
reply in a ```` ```json ```` fence: **866 of 866** of its saved judge replies in llm-evalkit's
results (27 `judgments.jsonl` files) are one fenced block. `tests/test_s24q.py` checks, with
fixture replies in that shape and no model: a fenced reply, keys in either order, escaped
quotes and `*emphasis*` inside the reason, an Indonesian reason, prose after the fence, prose
before a fence or before a bare object, a fence with no language tag or with `JSON` all parse;
`"not supported"` (a space), `"Not_Supported"`, `"supported "` (a trailing space), capitalised
keys, an empty reason, two objects, two fenced blocks and a reply cut off are re-asked; a
re-asked reply that then comes
right is a verdict, and three unusable replies are an `error`. **Errors count against the run**:
more than 5% of requests ending in `error` is "uninterpretable", as in S24o and S24p. The prompt
is not adapted to gemma (its template sends the system prompt inside the first user turn).

## The rule (primary), S24p's

1. **Primary 1, catches**: of the 23 catch-set answers, the number with at least one wrong
   citation judged `not_supported` (`unclear` and `error` are not catches).
2. **Primary 2, flags**: of the 178 fully correct answers, the share flagged `not_supported`.
3. **Verdict**, in this order (`citation_support.verdict`, unchanged):
   - "uninterpretable": more than 5% of judge requests end in `error`, or the largest prompt
     of one request plus 512 exceeds **4,096** tokens;
   - "too few to tell": fewer than 10 catch-set or 40 fully correct answers (not possible
     here: 23 and 178);
   - **"fit as a screen": at least 17 of 23 caught** (17/23 = 0.739 ≥ 11/15) **and at most 17
     of 178 flagged** (0.096; 18 is 0.101);
   - "catches, but flags too many correct answers": at least 17 caught, 18 or more flagged;
   - **"misses": 10 or fewer caught** (10/23 = 0.435 ≤ 7/15);
   - otherwise (11 to 16 caught) "partial".

## Secondary analyses (registered; they qualify the primary, they don't replace it)

1. **Self-judging.** gemma3:12b wrote one of the three answer sets, and a judge may be lenient
   (or harsh) on text it wrote. **The same rule on the answers gemma3:12b did not write** (no
   answer whose `files` include `new-answers/gemma3-12b.json`, so word-for-word repeats it also
   gave are out too): **13 catch-set answers** (llama3.1:8b 7, sailor2:8b 6) and **100 fully
   correct**. Both floors are met. Cut-offs by the same shares: fit at **at least 10 of 13**
   caught and **at most 10 of 100** flagged; misses at 6 or fewer; 7 to 9 partial. Reported
   beside it, with the same rule, gemma3:12b's own answers: 10 catch-set, 78 fully correct
   (fit at 8 or more and at most 7 flagged). S24p's judge on the same subsets: 9 of 13 and 7 of
   100; 5 of 10 and 5 of 78. A subset's verdict uses **the whole run's** error rate and context
   check, so a subset is "uninterpretable" only when the primary is.
2. **Paired against S24p's judge**, the same answers: on the catch set, caught by both, by
   gemma3:12b only, by qwen2.5:14b-8k only, by neither, with an exact two-sided McNemar p; the
   same for flags on the fully correct answers. Descriptive: no verdict rides on it. The script
   refuses the comparison unless S24p's file holds exactly the same answers, read the same way.
3. **By generator** (the first file an answer is in), by tier, with `unclear` counted, by
   distinct question, and everything else S24p's summary reports, unchanged.

**How the primary and secondary 1 are read together:**

| Primary | Without gemma's answers | What the README says |
|---|---|---|
| fit | fit | With gemma3:12b judging, the check meets S24p's bar on these answers, also without the judge's own: S24p's shortfall is consistent with the judge (qwen2.5:14b-8k) being the cause. Recommended only after a test on answers neither judge has seen. |
| fit | partial, misses, or catches but flags too many | It meets the bar, but not on the answers gemma3:12b didn't write: the pass may lean on self-judging; not recommended. |
| fit | too few to tell | Not possible with 13 and 100 (the floors are 10 and 40); if it happened, no conclusion on self-judging. |
| catches, but flags too many | any | A stricter judge catches more but flags too many correct answers: the shortfall is partly the judge, and this judge trades it for false alarms; not recommended. |
| partial or misses | any | At this size (23 answers), changing the judge to gemma3:12b doesn't close the gap (a judge that catches 8 in 10 would still fall short about one time in six): the next suspect is the check itself (the judge sees only the cited clause; the prompt's rule on restated clauses). |
| too few to tell or uninterpretable | any | No conclusion. |

**What it decides.** Nothing in the default pipeline changes, whatever the verdict: the check
is not wired into `generate`, the API or the gate. S24p's verdict stands as it is ("partial",
with qwen2.5:14b-8k); this is a separate row.

## Power and size

- The sets are fixed (23 and 178), not samples, so "power" here is about the judge's per-answer
  rates. Treating answers as independent: if gemma3:12b catches a wrong-point citation with
  probability 0.7, the chance of at least 17 of 23 is 0.44; at 0.8, 0.84; at 0.9, 0.99; at
  qwen's observed 0.61, 0.14. The flag bar: at a true flag rate of 0.067 (qwen's), P(at most 17
  of 178) = 0.95; at 0.08, 0.82; at 0.10, 0.48; at 0.12, 0.19; at 0.15, 0.02. So the test
  separates "about 0.8 or more" from "about 0.6", not finer.
- The 23 fall on **15 questions** (some for two or three generators), so they are not
  independent and the real uncertainty is wider. 17 of 23 has an exact 95% interval of 0.52 to
  0.90; 17 of 178, 0.06 to 0.15.
- Secondary 1 is smaller: 10 of 13 has 0.46 to 0.95. At a catch probability of 0.8 it passes
  with probability 0.75. It can show a pass that doesn't depend on the judge's own answers; it
  can't show a difference between the two subsets.
- Paired comparison: qwen missed 9 of the 23. If gemma3:12b catches all 9 and loses none, the
  exact McNemar p is 0.004; 6 against 0 gives 0.031; 5 against 1 gives 0.22. Reaching 17 needs
  a net gain of at least 3 over qwen's 14.

## Expectation, written before the run (not part of the rule)

gemma3:12b is a stricter judge than qwen2.5:14b on this kind of question (S6t, S6u). Expected:
**15 to 20 of 23 caught**, and more flags than qwen's: **10 to 25 of 178**. Rough odds: "fit as a
screen" 40%, "partial" 30%, "catches, but flags too many correct answers" 25%, "misses" 5%.
Self-judging: it catches a smaller share of its own 10 than of the other 13. Most of its new
catches over qwen are among the 6 misses that restate a clause for a question it isn't about. 0
to 3 errors (fenced replies parse; a re-ask fixes most of the rest); the largest prompt well
under 3,584 tokens.

## The run's protocol and the memory plan

- **Server**: a private Ollama 0.40.18 on `127.0.0.1:11435`, started for this run with
  `LLAMA_ARG_CACHE_RAM=0` (its log must say "prompt cache is disabled"),
  `OLLAMA_MAX_LOADED_MODELS=1` and `OLLAMA_MODELS=E:\ollama\models`, no `OLLAMA_CONTEXT_LENGTH`;
  the main server on 11434 left alone with nothing loaded; no other `llama-server.exe` running;
  Docker stopped; stopped after the run. Before the `watchdog:` line, the server's log is read
  for the judge load's context (`llama_context: n_ctx`, at least 4,096) and "prompt cache is
  disabled"; either missing makes it `watchdog: void: <the lines>`.
- **Memory**: committed memory at most 20.0 GB at the start (`run` refuses above it; with
  Docker stopped the PC idles at about 17.6 to 20.5 GB); the commit watchdog
  (`commit-watchdog-evalkit.ps1`, stop file deleted first, acts at 39 GB) and the RAM watchdog
  (28 GB total) running for the whole run; one model loaded; the judge unloaded by the script
  at the end. The `watchdog:` line uses S24o's definition of acting.
- **One final run.** `run` writes and pushes its `started` line before the first request and
  refuses once a finished, non-void run is on `origin/main`; every attempt is in
  `attempts.txt`. A crash needs a `crash: <cause>` line pushed before another attempt, and
  nothing registered may change after the first attempt starts.

## What it shows and what it doesn't

- Everything S24p's registration lists still holds: new answers on old questions, a catch set
  resting on Claude-written gold annotations, clause-level checking, the judge sees only the
  cited clause, one prompt, one server build.
- **One other judge**, not judges in general: a result says what gemma3:12b does with this
  prompt, not what a bigger or differently trained judge would do.
- **Seen data, chosen judge**: see above. A pass is not a replication.
- **Self-judging** is handled by excluding the judge's own answers, at the cost of size (13 and
  100).
- **The paired comparison has a family confound of its own**: S24p's judge (qwen2.5) shares its
  base model with sailor2:8b, so catches gemma3:12b makes on sailor2:8b's answers and qwen
  missed may reflect qwen's leniency there as much as gemma's strength. It is reported by
  generator for that reason.
- The flag rate is an upper bound on false alarms (S24p's reading found 6 of its 12 flags to be
  real errors). As in S24p, Claude may read the misses and the flags after the run, knowing the
  verdicts (post hoc, not blind, not part of the rule).

## The exact commands

```sh
# a private server (PowerShell or cmd, as S24p's):
#   OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0 OLLAMA_MAX_LOADED_MODELS=1
#   OLLAMA_MODELS=E:\ollama\models ollama serve
uv run python scripts/citation_support_s24q.py plan     # S24p's counts, prompts sha256 f6ccc5b9...
uv run python scripts/citation_support_s24q.py run      # commits and pushes as it goes
# the watchdog line (`<time> watchdog: none` or `watchdog: void: ...`), committed and pushed,
# before answers.json is opened; then
uv run python scripts/citation_support_s24q.py summary  # -> summary.json, with an "s24q" section
```

## Review before this was pushed

One fresh Opus review of the code and a draft of this file (no model run). It recomputed every
count, cut-off, power figure, interval and McNemar value here from S24p's `answers.json` and
found them right, confirmed both manifest digests, and found no high-severity problem. Fixed
before this commit (code in `f10c987`): `summary` compared the run's commit with HEAD only, so an
uncommitted edit, or an edit to S24p's verdicts, would have passed (now against the working
tree, S24p's file included, and checked before anything is written); a subset could have come
out "uninterpretable" on its own error rate (now the whole run's) and the reading table had no
row for that; the join key left out each answer's wrong citations; the 4,096-token context was
assumed, not checked (now read from the server's log, the run void below it); the reply count
(866 of 866, not 384, which was one folder's); `read_object` repairs more than fences (worded
now); missing reply-shape tests; the `plan` test checked only some keys; the memory note read
39 GB as a margin; the family confound in the paired comparison; the "partial or misses" row
needed "at this size". Left: no second review of these fixes.
