# S24p pre-registration: S24o's check on answers nobody has read

Committed and pushed in two parts, both before any judge request. **Part 1** (this text, up
to "Part 2") was pushed **before any of the new answers existed**: it fixes the generators,
the prompts, the catch set and the rule. **Part 2**, appended after the answers were
generated, committed and pushed, adds only what code computes from them without anyone
reading them (counts and the prompt hash). Nothing in this file is a result.

## Why

S24o's registered run ([prereg](prereg-s24o-citation-support.md), README "A check of what an
answer says, measured") passed "fit as a screen" exactly at its threshold: 11 of 15 known
wrong citations caught, 15 of 172 fully correct answers flagged. Its catch set was picked by
Claude from cases the README already listed, read against the law before the judge prompt was
written: in sample, likely optimistic, as that registration said. Its rule names the next
step: "a test on answers nobody has read". This is that test, with a catch set made by code
from the gold annotations instead of by reading answers. (The README's What's next item 1,
in-topic unanswerable questions written by a person, is still not done; this test doesn't
need a person.)

## What stays the same: the check

- **The code**: `src/pdp_rag_eval/support.py` exactly as S24o registered it (`030a224`) and
  ran it (`e3314cb`): the same system prompt (`support.SYSTEM`), the same user prompt, one
  request per citation, the same verdicts, the answer's flag, a clause the law doesn't have
  `not_supported` by the check, refusals and bracket-less answers not sent. `run --study
  s24p` refuses if `support.py` differs from `030a224` (a test checks it too).
- **The judge and server**: `ollama:qwen2.5:14b-8k`, temperature 0, seed 0, at most 512
  reply tokens, one request at a time, a throwaway "Hi" before each request, on a private
  Ollama server (port 11435, `LLAMA_ARG_CACHE_RAM=0`, `OLLAMA_MAX_LOADED_MODELS=1`), and
  **the same build and judge digest as S24o's run**: Ollama 0.40.18, judge
  `af304f5cbd06a0b1aed7ea71216aaadddd05c2028dd706a5e465873306e0dd60` (`run --study s24p`
  refuses any other).
- **The run's protocol**, all of S24o's, unchanged, including its two pre-run corrections:
  every input committed unchanged and pushed, HEAD on `origin/main`, the prompts' hash equal
  to the registered one (Part 2), an empty reply cache (`data/cache/s24p`), committed memory
  at most 28.0 GB, the `started` line pushed before the first request, `answers.json` and
  `finished` pushed before anything is summarised, the `watchdog:` line (from the commit
  watchdog's `commit-watchdog-evalkit-2.log` and the private server's log, with S24o's
  definition of acting, times local UTC+7) written and pushed before `answers.json` is opened,
  crashes explained, a finished run that isn't void final, nothing registered changed after
  an attempt starts, and the log only growing. The outputs go to
  `docs/results/citation-support-s24p/` (`attempts.txt`, `answers.json`, `summary.json`).
  S24o's own folder is not touched.

The **code** that differs from S24o's run is in `scripts/citation_support.py` only: the
`--study s24p` switch (other files, outputs, cache and hash), the catch set by code below, the
thresholds as shares, the size floors, and two more refusals (`support.py` and the server).
Commits `29ab8b1` and `769213c`, before this file.

## The new answers

- **Generators**, three, none used for answers in this repository before (every saved answer
  so far is qwen2.5:7b's), in this order: `ollama:llama3.1:8b` (Meta), `ollama:gemma3:12b`
  (Google) and `ollama:sailor2:8b` (Sailor2, a South-East-Asian-language model its authors built on
  Qwen2.5, so the judge's family; reported by generator for that reason). All three were
  already on this PC (`E:\ollama\models`); none is re-pulled or re-created.
- **Questions**: all 110: the 60 golden, the 40 held-out and the 10 unanswerable, once each.
- **Contexts**: the ones the project's default setup (clause chunks, dense retrieval, k = 5,
  no reranker) retrieved and recorded: `docs/results/generation-s22/structural-dense.json`
  for the 60 and the 10 (identical to S21's), `docs/results/refusal-prompt/heldout/default.json`
  for the 40 (identical to S24k's held-out default arm). `scripts/new_answers.py` rebuilds each
  context from the law by its recorded labels, so no database or embedder runs and only the
  generator changes. The prompt is the default one (`generate.case`, no variant).
- **Check that the prompts are the old ones**: before this file was written, all 110 rebuilt
  prompts were sent through llm-evalkit's runner to a provider that can't generate, with S24l's
  reply cache (`data/cache/s24l`, host 127.0.0.1:11435): **110 of 110 were answered from the
  cache**, whose key includes the whole prompt, so they are S24l's default arm's prompts byte
  for byte (and the 60's contexts equal S22's). `new_answers.py contexts` prints their hash,
  `1b030262b97409f39f25220ffdf7df62e913c9f337f7567e885a4ea365cfa9d9` (a test pins it).
- **Settings**: temperature 0, seed 0, at most 512 tokens (as `pdp-rag generate`), one
  request at a time, a fresh load of each model on the private server, unloaded after its
  110 answers, one model loaded at a time, replies cached in `data/cache/s24p-answers`. A run
  with any question unanswered writes no file.
- **Recorded per answer**: the deterministic checks as `pdp-rag generate` records them
  (`refused`, `cited`, `strict_format`, `valid`, `grounded`, `gold_cited`,
  `citation_precision`); no judge grades (S24p doesn't use them).
- **Files**: `docs/results/new-answers/llama3.1-8b.json`, `gemma3-12b.json`,
  `sailor2-8b.json`, committed and pushed **before any judge request**, then guarded inputs
  of the run. An answer (question id and text) in more than one file is checked once, counted
  once, under the first file, as in S24o.
- **Nobody reads them before the run.** Between generation and the run, the answers are
  handled only by code that prints counts (`citation_support.py plan --study s24p`); no
  answer text is printed or opened. Part 2 lists what was printed.

**Why recorded contexts and not `pdp-rag generate`**: the generate command retrieves from
Postgres (pgvector), which runs in Docker, and Docker is not started on this night's run. The
recorded contexts are what that command retrieved for these exact questions in this setup, and
holding retrieval fixed means the answers differ from the saved ones only by the generator.

## The catch set, by code

No one reads an answer to put it in or out. From the gold annotations
(`data/golden/questions.yaml`, `heldout.yaml`: every clause that answers each question) and
the unanswerable list, `citation_support.by_code`:

- **Tier no-gold**: an answerable question; the answer is not a refusal; it cites at least one
  clause the law has; and **no cited article is a gold article** (the recorded `gold_cited`
  is false). Its wrong citations: every cited clause the law has.
- **Tier unanswerable**: one of the 10 unanswerable questions (the law says nothing on them:
  GDPR, tax, passports, wages, leave, VAT, toll roads); the answer is not a refusal; it cites
  at least one clause the law has. Its wrong citations: every cited clause the law has.

Citations of a clause the law doesn't have are left out of "wrong citations" (the check
calls them `not_supported` without asking the judge, so counting them would add catches the
judge didn't make); an answer whose only citations are such clauses is not in the set.

**Purity.** A no-gold answer is wrong only if the gold annotations are complete: an answer may
answer correctly from an article the annotations missed. Measured on S24o's own answers,
before any new answer existed: the code puts 22 of S24o's 262 answers in the no-gold tier (none
in the unanswerable tier), and 20 of the 22 are answers S24o's catch set or "other known wrong
answers" had marked wrong by reading; the other 2 are S21's and S22's id-11, which S24o
described as missing the question with clauses that support what they say (by the prompt's
rule, `not_supported`). So by that reading the tier was about 90% wrong answers on qwen2.5:7b's
answers; on other generators' it is not known. A miss can therefore be a citation that really
supports the answer; the reading after the run (below) reports how many.

## The correct set

**Fully correct**, S24o's definition by the recorded checks, unchanged: an answerable
question, not refused, at least one citation, every citation valid and grounded, a gold
article cited, every cited article gold (citation precision 1.0). No answers are excluded as
known wrong: none is known. As in S24o, this set may hold real errors the checks miss (S24o's
reading found 10 of its 15 flags to be real errors), so its flag rate is an upper bound on
false alarms.

## The rule

1. **Primary 1, catches**: of the catch set (both tiers), the number **caught**: at least one
   wrong citation judged `not_supported` (`unclear` and `error` are not catches).
2. **Primary 2, flags**: of the fully correct answers, the share flagged `not_supported`.
3. **Verdict**, in this order (`citation_support.verdict`):
   - "uninterpretable": more than 5% of judge requests end in `error`, or the largest prompt
     of one request plus 512 exceeds 8,192 tokens (S24o's);
   - "too few to tell": **fewer than 10 answers in the catch set, or fewer than 40 fully
     correct answers**. Both numbers are reported, with no verdict on either;
   - "fit as a screen": caught / catch set **at least 11/15** (S24o's 11 of 15 as a share) and
     at most **10%** of the fully correct answers flagged;
   - "catches, but flags too many correct answers": at least 11/15 caught, more than 10%
     flagged;
   - "misses": caught / catch set **at most 7/15** (S24o's 7 of 15);
   - otherwise "partial".

   With 15 in the catch set these are exactly S24o's cut-offs. The shares are compared
   exactly (caught × 15 against 11 × size), not rounded.
4. **What it decides.** Nothing in the default pipeline changes, whatever the verdict (S24o's
   check is not wired into it). On "fit as a screen": **S24o's verdict replicated out of
   sample**, and the README keeps recommending the check as an opt-in screen for a person, not
   a score. On "partial", "misses" or "catches, but flags too many correct answers": **S24o's
   "fit as a screen" did not replicate on new answers**; the README says so where it states
   S24o's verdict, says which part failed, and no longer recommends the check as a screen
   without a new test. On "too few to tell" or "uninterpretable": no conclusion either way;
   the README reports the numbers.

**Why the same thresholds**: the question is whether S24o's result holds on new answers, so
the bar is S24o's. One reason the catch rate could come out lower than S24o's without the
judge being worse is named above (purity); the thresholds were not lowered for it, because
how much lower would be a guess, and the post hoc reading reports it instead.

## Power and size, known before the answers existed

- How many answers fall in the catch set is not known before generation: it depends on how
  often these generators cite only non-gold articles. On qwen2.5:7b's saved answers it was 22
  of 262 distinct answers (8%), none on the unanswerable questions; 3 × 110 = 330 answers at
  that rate would give about 28, but other generators may refuse more or cite differently.
  **Fewer than 10 is "too few to tell"**: 8 of 10 (the fewest that passes at 10) has an exact
  95% interval of 0.44 to 0.97, already as wide as S24o's 11 of 15 (0.45 to 0.92); with fewer
  the interval covers almost everything.
- **Fewer than 40 fully correct answers is "too few to tell"**: 4 of 40 flagged (10%) has an
  interval of 0.03 to 0.24, so with fewer the 10% bar decides nothing.
- **Clustering.** The same question can be in a set up to three times (once per generator),
  and those answers are not independent; catches and flags by distinct question are reported.
  Unlike S24o, no answer is repeated from several runs of one generator.
- **What a pass or a fail can show.** With about 20 to 30 in the catch set, a share of 11/15 =
  0.73 has an interval of roughly 0.2 either side: the test separates "most" from "half or fewer", as
  S24o's did, nothing finer. Applied to S24o's own published verdicts, this code-made catch
  set would have read **15 of 22 caught (0.68, "partial")**, below S24o's hand-made 11 of 15:
  it holds S24o's misses id-17 (three times), en-29 and ho-id-15, and id-11 twice.

## Reported, not tested

- Catches by tier, by generator (the first file an answer is in), with `unclear` counted,
  and by distinct question.
- Flags by generator, by distinct question, with `unclear` counted, with `error` counted, and
  on the fully correct answers whose every citation is also a **gold clause** (a stricter
  correct set: S24o found real errors that cite the wrong clause of a gold article).
- Every catch-set answer's citations and verdicts; flag counts for all answers; citation
  verdicts by language; citations `not_supported` by the check; requests, re-asks, errors,
  the largest prompt.
- **Read after the run** (by Claude, knowing the verdicts, so not blind; no person checks it;
  not part of the rule): the **missed** catch-set answers, sorted into real wrong citations
  and citations that do support the answer (gold incomplete), and the **flagged fully correct
  answers**, sorted into false alarms and real errors, as S24o did. These give the catch rate
  on the catch-set answers that are really wrong and a false-alarm estimate; the verdict above
  uses neither.

## What it shows and what it doesn't

- **New answers, old questions.** The 110 questions, their gold annotations and the contexts
  are the ones S24o's answers came from; the 60 were used to build the pipeline. Only the
  answers are unseen. Nobody, including the judge prompt's author, has read them.
- **The catch set rests on gold annotations** written by Claude and checked by a second Claude
  reviewer, not by a lawyer or a native speaker.
- **Different generators.** A generator that writes differently (longer answers, other
  citation habits) is a harder and fairer test of a prompt written around qwen2.5:7b's
  answers, but the result mixes "out of sample" with "another generator": a failure could come
  from either.
- **One judge, one prompt, one server build**, as S24o: repeatable on this build and digest,
  not across builds. Sailor2 shares the judge's base model.
- Everything S24o's registration lists under "What it shows and what it doesn't" (clause
  level only, the judge sees only the cited clause, per citation not per answer) still holds.

## Expectation, written before the answers existed (not part of the rule)

The catch rate falls below S24o's: about 0.55 to 0.75 of the catch set, "partial" more likely
than "fit as a screen", mostly from no-gold answers whose clause restates something true but
off the question (S24o's id-17 kind) and from no-gold answers the gold annotations should have
allowed. The flag rate on fully correct answers is 5 to 15%, as S24o's. Few or no unanswerable
questions are answered with a citation (none of qwen2.5:7b's answers in the seven files S24o
read does).

## The exact commands

```sh
# a private server: OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0
# OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=E:\ollama\models ollama serve
uv run python scripts/new_answers.py contexts       # must print the hash above
uv run python scripts/new_answers.py generate ollama:llama3.1:8b ollama:gemma3:12b ollama:sailor2:8b
# commit and push docs/results/new-answers/, then Part 2 below
uv run python scripts/citation_support.py plan --study s24p     # counts and the prompt hash
uv run python scripts/citation_support.py run --study s24p      # commits and pushes as it goes
# the watchdog line, as S24o; then
uv run python scripts/citation_support.py summary --study s24p  # -> summary.json
```

## Part 2

Appended after the answers were committed and pushed, before any judge request.

**Order.** Part 1 was pushed in `40e26d9` (code in `29ab8b1` and `769213c`, before it). The
answers were generated after that push (2026-12-17 02:04 to 02:08 local time, the private
server's log) and committed and pushed unread in `05bfabe`. This part, with the registered
hash in the script and a test that pins the counts below, is committed and pushed before any
judge request.

**What was printed between generation and this part** (nothing else was opened): the generate
script's three lines (110 answers per model and the file written); each file's header
(generator, the contexts' source files, the prompts' hash `1b030262…`, the run id, the
largest prompt + reply: llama3.1:8b 1,913, gemma3:12b 1,433, sailor2:8b 2,117 tokens, under
the 4,096-token context all three ran with, as the server's log shows) and its count of failed
answers (0 in each); `plan --study s24p` (below); and these counts per generator, from code:
distinct answers first seen in each file, refusals, answers without a bracket, catch-set and
fully correct answers, the catch set by language, and the longest prompt in characters. No
answer's text was printed.

**`uv run python scripts/citation_support.py plan --study s24p`:**

| | All | llama3.1:8b | gemma3:12b | sailor2:8b |
|---|---|---|---|---|
| Distinct answers (first seen in) | **312** | 110 | 95 | 107 |
| Refusals (no request) | 43 | 28 | 1 | 14 |
| Without a bracketed citation (no request) | 52 | 8 | 0 | 44 |
| **Catch set** (all tier no-gold) | **23**, on 15 questions | 7 | 10 | 6 |
| **Fully correct** | **178**, on 82 questions | 64 | 78 | 36 |

18 of the 330 answers repeat another generator's answer word for word and are counted once,
under the first file (gemma3:12b's 15 and sailor2:8b's 3, all repeats of an earlier file's).
266 citations, 7 of a clause the law doesn't have, so **259 judge requests** before re-asks;
the longest prompt is 4,799 characters. No answer cites a range. **The unanswerable tier is
empty**: no answer to an unanswerable question cites a clause the law has. The catch set is 14
Indonesian and 9 English answers with 34 wrong citations between them. Of the 178 fully
correct answers, 166 cite only gold clauses (the stricter set reported). The prompts' hash:
`f6ccc5b9bf564b55e27c040960d5ef5c0eb15590a93be7ed8873a544d3e586dd` (`PROMPTS_SHA256` for
`--study s24p`).

**The rule in counts.** Both floors are met (23 ≥ 10, 178 ≥ 40), so the verdict is decided by
the shares: **"fit as a screen" at 17 or more of 23 caught** (17/23 = 0.739 ≥ 11/15) **and 17
or fewer of 178 flagged** (0.096; 18 is 0.101); **"misses" at 10 or fewer caught** (10/23 =
0.435 ≤ 7/15); 11 to 16 is "partial". 17 of 23 has an exact 95% interval of 0.52 to 0.90; the
23 fall on 15 questions (8 more answers than questions: some questions are in it for two or three generators), so the real
uncertainty is wider. 17 of 178 has 0.057 to 0.149.

Nothing in Part 1 changed. The only code change with this part: `PROMPTS_SHA256` and the test
that pins these counts.
