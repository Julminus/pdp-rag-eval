# S24r pre-registration: a revised question to the judge, tested on fresh answers

Committed and pushed in two parts. **Part 1** (this text, up to "Part 2") is pushed **after
the revised prompt was developed and frozen and before any of the fresh answers exist**: it
fixes the frozen prompt, the generators, the catch set, the correct set and the rule. **Part
2**, appended after the fresh answers are generated, committed and pushed unread, adds only
what code computes from them without anyone reading them (counts and the two prompt hashes),
before the first test judge request. Nothing in this file is a result of the test.
The code and the development records are in `3a57b16`, before this file; no fresh answer had
been generated when it was pushed (`docs/results/new-answers-s24r/` doesn't exist yet).

## Why

S24o's check asks a judge whether the cited clause supports what the answer says where it
cites it, "read as an answer to the question". On S24p's 312 answers nobody had read, with
qwen2.5:14b-8k judging, it caught **14 of 23** code-made wrong-point citations ("partial";
17 were needed); with gemma3:12b judging the same prompts (S24q), **6 of 23** ("misses").
Claude's post hoc, non-blind reading of both: the judge compares the clause with the
statement, but rarely asks whether the clause is about what the **question** asks. Six of
S24p's nine misses restate their clause, or nearly, for a question it isn't about; gemma3:12b's
reasons on its 17 misses weigh the clause against the statement and, with one exception,
never mention the question. S24o's prompt does state the rule ("statements that repeat the
excerpt correctly but offer it as the answer to a question it is not about are not
supported"), but as one clause of the `not_supported` definition, not as a step.

**The question:** with a prompt that asks the judge, as two named steps, whether the cited
clause is about what the question asks **and** whether it supports the statement, does the
check meet S24p's bar on fresh answers that nobody, including the prompt's author, has read?
And does it beat S24o's prompt on the same fresh answers with the same judge?

## The revised check

`src/pdp_rag_eval/support_s24r.py`. Everything is S24o's `support.py` (which is not edited:
S24o's, S24p's and S24q's rebuilds guard it) except two texts: the **system prompt** and the
**closing request**. The same inputs (the question, the whole answer, the bracket(s) carrying
the citation, the cited clause's text from the law), one request per citation, the same three
verdicts, the same answer flag, the same parser (`support.parse`: a `verdict` and a non-empty
`reason`; other keys are kept only in the raw reply), the same re-asks, isolation and failure
handling. The revised prompt:

- tells the judge a citation is right only if the excerpt (1) is about what the question
  asks and (2) says what the answer says where it cites it, and to check both in that order;
- asks it to name the point the question asks about and the point the excerpt is about, in
  the same terms, and names what counts as a different point (another right or duty, another
  party, another step of the same process, a duty where a sanction is asked about, a general
  rule where a special case is asked about);
- keeps S24o's definitions of `supported` and `unclear`, its rule that a bracket with no
  statement offers the excerpt as the answer, "judge only this excerpt", and "where the answer
  cites more than one excerpt, this excerpt only has to be about, and support, the part of the
  question it is cited for";
- asks for `{"question_asks": …, "excerpt_is_about": …, "reason": …, "verdict": …}`, in that
  order.

**Frozen version: v1**, SHA-256 of its two texts (`json.dumps` of the pair,
`citation_support_s24r.version_sha256`) **`a74982b22b2dc7fb5462926c0e9cbb91098bcd67f596ec8997393d46d4ebe5aa`**. A test pins both; any change after
this file is pushed is an amendment, listed as one.

## How it was developed: every version tried, and its numbers (in sample)

Development used **S24p's 312 answers** (the dev set: already read, with S24p's verdicts and
Claude's post hoc reading public) and S24p's judge, qwen2.5:14b-8k, on the private server
(Ollama 0.40.18, digest `af304f5c…`, `LLAMA_ARG_CACHE_RAM=0`, one model, a fresh load per
version), with S24p's code-made catch set (23) and fully correct set (178). Each version's
every verdict, reason and raw reply, its prompt texts and its numbers are in
`docs/results/citation-support-s24r-dev/<version>.json` (a test checks each file's texts
against the code and its numbers against what the code makes of its answers).

The selection rule, written down (with its time, in a local note) after v1's numbers and
before v2 ran: **freeze the version with the most catches among those that flag at most 17 of
the 178** (S24p's limit), a tie going to fewer flags, then to the earlier version; at most three
versions. Three were tried, in this order (times UTC, the PC's clock):

| Version | What changed | Caught (of 23) | Fully correct flagged (of 178) | By S24p's rule | Paired with S24p's run (S24o's question, same judge): catches gained / lost; flags gained / lost | Run |
|---|---|---|---|---|---|---|
| S24o's question (S24p's run) | | 14 | 12 (0.067) | partial | | 2026-12-16 19:11-19:15Z |
| **v1** | the two steps, the two named points, five kinds of "different point" | **17** | **14 (0.079)** | fit as a screen (exactly at 17) | 4 / 1 (p = 0.375); 7 / 5 (p = 0.77) | 20:16-20:21Z |
| v2 | v1, and: keep every detail of the question (party, act, condition); name the excerpt's own conditions; a rule that applies only in a case the question doesn't ask about is a different point; "write every field in English" | 19 | 19 (0.107) | catches, but flags too many | 6 / 1 (p = 0.125); 12 / 5 (p = 0.14) | 20:22-20:28Z |
| v3 | v2 without "a general rule where the question asks about a special case", and "a rule that covers the party or case the question asks about is about it (a duty of every controller, asked about a hospital)" | 17 | 20 (0.112) | catches, but flags too many | 4 / 1 (p = 0.375); 12 / 4 (p = 0.077) | 20:29-20:34Z |

All three: 259 requests, 0 errors, 0 re-asks; largest prompt 1,409 / 1,471 / 1,489 tokens.
v2's new flags (read by Claude to write v3) were mostly a general duty faulted for not naming
the question's case (a controller's duty of confidentiality, asked about a hospital) or a
clause faulted for not stating the question's scenario; v3's change didn't bring them down.
**By the rule, v1 is frozen**: the only version within 17 flags. Its seventeen catches are
exactly S24p's bar, so on the dev set it passes with no margin.

**These are in-sample numbers.** The prompt was written knowing S24p's misses and the post
hoc reading of them, and the examples of "a different point" were chosen with those misses in
mind (deleting vs changing data, a duty vs a sanction, a general rule vs a corporation's case).
A version was then picked on the same answers. So the dev numbers are optimistic by an unknown
amount, and say nothing about new answers: that is what the test below is for.

## The test: fresh answers nobody has read

- **Generators**, three, never used for answers (or as judges) in this repository (`git grep`
  finds none of their names before this study), all already on this PC (`E:\ollama\models`),
  none pulled or re-created, in this order: **`ollama:llama3.2:3b`** (Meta),
  **`ollama:qwen2.5:3b`** (Alibaba; **the judge's family**, as sailor2:8b was in S24p) and
  **`ollama:gemma3:4b`** (Google; gemma3:12b's family, which wrote S24p's answers). Results are
  reported by generator for that reason. They are smaller (3 to 4B) than S24p's (8 to 12B):
  more refusals, fewer brackets or more wrong citations are possible, so the sizes of the sets
  below are not known in advance.
- **Questions, contexts, prompt, settings**: S24p's exactly: the 60, the 40 and the 10
  unanswerable questions once each, the default prompt (`generate.case`), on the contexts the
  default setup recorded (S22's structural-dense for the 60 and the 10, S24l's held-out
  default for the 40), rebuilt from the law by label by `scripts/new_answers.py` (not edited;
  `citation_support_s24r.py generate` points it at its own folder and cache). The prompts'
  hash is S24p's `1b030262…` (a test pins it). Temperature 0, seed 0, at most 512 tokens, one
  request at a time, each model loaded fresh on the private server and unloaded after its 110
  answers; replies cached in `data/cache/s24r-answers`. A run with any question unanswered
  writes no file.
- **Files**: `docs/results/new-answers-s24r/llama3.2-3b.json`, `qwen2.5-3b.json`,
  `gemma3-4b.json`, with the deterministic checks as `pdp-rag generate` records them,
  **committed and pushed unread before any judge request**. An answer (question id and text)
  in more than one file is checked once, under the first file.
- **Nobody reads them before the run.** Between generation and the runs, only code that
  prints counts touches them (`citation_support_s24r.py plan`, per-generator counts); no
  answer text is printed or opened. Part 2 lists what was printed.

## The catch set and the correct set: S24p's, by code

Unchanged from S24p (`citation_support.by_code`, `fully_correct`):

- **Catch set**: an answer to an answerable question that is not a refusal, cites at least one
  clause the law has and **no gold article** (tier no-gold); or an answer to an unanswerable
  question citing any clause the law has (tier unanswerable). Its wrong citations: every real
  clause it cites. A catch: at least one of them judged `not_supported` (`unclear` and `error`
  are not catches).
- **Fully correct**: an answerable question, not refused, at least one citation, every
  citation valid and grounded, a gold article cited, every cited article gold. Flagged: the
  answer's flag is `not_supported`.

The purity caveat is S24p's: a no-gold answer is wrong only if the gold annotations are
complete. On S24p's answers Claude's post hoc reading found all 23 to be real wrong-point
citations (one borderline); on these generators it is not known.

## The rule

**Primary (the revised question):**

1. **Catches**: of the catch set, the number caught.
2. **Flags**: of the fully correct answers, the share flagged `not_supported`.
3. **Verdict**, in this order (`citation_support.verdict`, with S24p's integers as shares):
   - "uninterpretable": more than 5% of judge requests end in `error`, or the largest prompt
     of one request plus 512 exceeds 8,192 tokens;
   - "too few to tell": **fewer than 10 answers in the catch set, or fewer than 40 fully
     correct answers** (S24p's floors). Both numbers are reported, with no verdict on either;
   - "fit as a screen": caught / catch set **at least 17/23** (S24p's 17 of 23 as a share,
     0.739) and **at most 10%** of the fully correct answers flagged;
   - "catches, but flags too many correct answers": at least 17/23 caught, more than 10%
     flagged;
   - "misses": caught / catch set **at most 10/23** (S24p's 10 of 23, 0.435);
   - otherwise "partial".

   The shares are compared exactly (caught × 23 against 17 × size), not rounded. **Why 17/23
   and not S24p's 11/15:** S24p wrote its rule as S24o's 11 of 15 as a share, which at 23 was
   17; this test's brief named "S24p's 17/23 share", and at some sizes the two differ (at 15,
   17/23 needs 12 where 11/15 needs 11), so the stricter one, the integer S24p actually had to
   reach, is used. Part 2 states the exact integers for the realised sizes.
4. **What it decides.** Nothing in the default pipeline changes, whatever the verdict (the
   check is not wired into `generate`, the API or the gate). On "fit as a screen": the revised
   question meets S24p's bar on answers nobody had read, and the README recommends the revised
   check (not S24o's) as an opt-in screen for a person, not a score, with this test's limits.
   On "partial", "misses" or "catches, but flags too many": the revised question doesn't meet
   the bar on fresh answers; the README says which part failed and recommends neither check
   as a screen. On "too few to tell" or "uninterpretable": no conclusion; the README reports
   the numbers and says so plainly, and **the rule is not changed to get a verdict** (no
   pooling with the dev set, no lowered floor).

**Secondary (registered; it qualifies the primary and doesn't replace it): S24o's question
on the same fresh answers.** The same judge, server, settings, answers, catch set and correct
set, with S24o's `support.py` prompt (the "original arm"), run after the primary as its own
attempt (its own `attempts.txt`, cache and fresh model load):

- its counts and its verdict by the same rule, reported;
- **paired, answer by answer**: on the catch set, caught by both, by the revised question
  only, by the original only, by neither, with an exact two-sided McNemar p; the same for
  flags on the fully correct answers. **Descriptive**: no verdict rides on it, and with a
  catch set of this size only a large difference can show (on the dev set the revised
  question gained 4 and lost 1: p = 0.375).

**How the two are read together:**

| Primary (revised) | Original on the same answers | What the README says |
|---|---|---|
| fit | below fit | The revised question meets the bar where S24o's doesn't, on the same fresh answers: consistent with the question being the gap. |
| fit | fit | Both meet the bar on these answers: the fresh set may be easier than S24p's; the paired table says whether the revised question adds catches. |
| below fit | any | The revised question doesn't meet the bar on fresh answers; the paired table says whether it still catches more than S24o's. |
| too few to tell or uninterpretable | any | No conclusion. |

## Power and size

- The catch-set size is unknown until the answers exist. S24p's three 8 to 12B generators put
  23 of 312 distinct answers in it (7%); qwen2.5:7b's saved answers 22 of 262 (8%). At 7% of
  about 300, about 21; smaller models may refuse more (fewer) or cite worse (more). **Under 10
  is "too few to tell"**: 8 of 10 has an exact 95% interval of 0.44 to 0.97.
- Treating answers as independent, at a true catch rate of 0.8 the chance of reaching 17/23
  is 0.84 at a size of 23, 0.68 at 10; at S24p's observed 0.61 it is 0.14 at 23. So the test
  separates "about 0.8 or more" from "about 0.6", not finer. Answers cluster on questions (the
  same question for two or three generators), so the real uncertainty is wider; catches by
  distinct question are reported.
- The flag bar: at a true flag rate of 0.067 (S24p's) the chance of at most 10% is about 0.9 at
  178 fully correct answers; with fewer correct answers the bar is noisier (40 is the floor).

## Reported, not tested

Everything S24p's summary reports (by tier, by generator, `unclear` counted, by distinct
question, the stricter gold-clause correct set, verdicts by language, requests, re-asks,
errors, the largest prompt), for both arms. Read after the runs (by Claude, knowing the
verdicts, so not blind; not part of the rule): the misses and the flags of the revised arm,
sorted as S24p's were (real wrong citations or gold incomplete; real errors or false alarms).

## What it shows and what it doesn't

- **New answers, old questions**: the 110 questions, their gold annotations and the contexts
  are S24o's and S24p's; only the answers are unseen.
- **A prompt developed on S24p's answers with this judge**: a pass shows the revised question
  carries over to fresh answers from other generators, with this judge, on this build; it
  doesn't show it works with another judge (S24q's gemma3:12b is not re-run).
- **Smaller generators** than the dev set's: a difference between dev and test mixes "out of
  sample" with "other, smaller generators".
- **qwen2.5:3b shares the judge's family**; it is reported by generator.
- Everything S24p lists still holds: clause-level checking, the judge sees only the cited
  clause, per citation not per answer, one judge, one prompt per arm, one server build, gold
  annotations by Claude, no person labelled anything.

## Expectation, written before the fresh answers existed (not part of the rule)

On fresh answers the revised question loses some of its dev margin (dev: 17 of 23 is exactly
at the bar): **about 0.6 to 0.8 of the catch set caught, "partial" a little more likely than
"fit"** (fit 40%, partial 45%, misses 5%, catches but flags too many 10%), flags 5 to 10%.
S24o's question on the same answers catches fewer (about 0.45 to 0.65), and the paired table
shows more catches for the revised question than for the original, with few the other way.
The small generators give a catch set of 15 to 35 and fewer fully correct answers than S24p's
(100 to 170); "too few to tell" is unlikely but possible on the correct set if the 3B models
refuse or misformat often.

## The run's protocol and the memory plan

S24p's protocol, for each arm (revised first, then original): every input committed unchanged
and pushed, HEAD on `origin/main`, the prompts' hash equal to the registered one (Part 2), an
empty cache (`data/cache/s24r`, `data/cache/s24r-original`), committed memory at most 28.0 GB,
the `started` line pushed before the first request, `answers.json` and `finished` pushed
before anything is summarised, the `watchdog:` line (from the commit watchdog's and the RAM
watchdog's logs and the private server's log for the run's window) written and pushed before
`answers.json` is opened, crashes explained, a finished run that isn't void final, nothing
registered changed after an attempt starts, the log only growing. The server: Ollama 0.40.18
on `127.0.0.1:11435` with `LLAMA_ARG_CACHE_RAM=0`, `OLLAMA_MAX_LOADED_MODELS=1`,
`OLLAMA_MODELS=E:\ollama\models`; judge digest `af304f5c…` (`run` refuses any other); 11434
left alone; no other `llama-server.exe`; Docker down; the GPU lock held. Outputs:
`docs/results/citation-support-s24r/` and `docs/results/citation-support-s24r-original/`.
The revised arm's `summary` refuses until the original arm's summary is committed, and adds
the paired table.

## The exact commands

```sh
# a private server: OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0
# OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=E:\ollama\models ollama serve
uv run python scripts/citation_support_s24r.py generate     # the three generators, in order
# commit and push docs/results/new-answers-s24r/ unread, then Part 2 below
uv run python scripts/citation_support_s24r.py plan         # counts and both prompt hashes
uv run python scripts/citation_support_s24r.py run          # the revised question (primary)
# its watchdog line, committed and pushed; then
uv run python scripts/citation_support_s24r.py run --arm original
# its watchdog line, committed and pushed; then
uv run python scripts/citation_support_s24r.py summary --arm original
uv run python scripts/citation_support_s24r.py summary      # + the paired table
```

## Part 2

Appended after the fresh answers were committed and pushed, before any test judge request.

**Order.** Part 1 was pushed in `b3115c7` (code and development records in `3a57b16`, before
it; its CI run created 2026-12-16 20:38:13Z). The answers were generated after that push
(03:36:53 to 03:38:37 local time, UTC+7, the last file written; the run ids `20261216T203653Z`, `T203732Z`,
`T203758Z`) and committed and pushed unread in `ad6f7d6`. This part, with both registered
hashes in the script and a test that pins the counts below, is committed and pushed before
any test judge request.

**What was printed between generation and this part** (nothing else was opened): the generate
step's three lines (110 answers per model and the file written); each file's header
(generator, retrieval, the contexts' source files, the prompts' hash `1b030262…`, S24p's,
the run id, the largest prompt + reply: llama3.2:3b 1,985, qwen2.5:3b 1,982, gemma3:4b 1,476
tokens, under the 4,096-token context the server gives them) and its count of failed answers
(0 in each); `plan` (below); and these counts per generator, from code: distinct answers
first seen in each file, refusals, answers without a bracket, catch-set and fully correct
answers, the catch set by language and tier, the number of wrong citations, the fully correct
answers citing only gold clauses, and each arm's request count and longest prompt in
characters. No answer's text was printed.

**`uv run python scripts/citation_support_s24r.py plan`:**

| | All | llama3.2:3b | qwen2.5:3b | gemma3:4b |
|---|---|---|---|---|
| Distinct answers (first seen in) | **297** | 110 | 93 | 94 |
| Refusals (no request) | 59 | 17 | 41 | 1 |
| Without a bracketed citation (no request) | 83 | 67 | 15 | 1 |
| **Catch set** | **22**, on 16 questions (21 no-gold, 1 unanswerable) | 3 | 5 | 14 |
| **Fully correct** | **113**, on 73 questions | 17 | 30 | 66 |

33 of the 330 answers repeat an earlier file's answer word for word and are counted once,
under the first file (qwen2.5:3b's 17 and gemma3:4b's 16). 190 citations, 10 of a clause the
law doesn't have, so **180 judge requests** per arm before re-asks; the longest prompt is
5,374 characters with the revised question and 4,861 with S24o's. No answer cites a range.
The catch set is 8 Indonesian and 14 English answers with 28 wrong citations between them;
**one answer to an unanswerable question cites a real clause** (the first in this repository).
Of the 113 fully correct answers, 104 cite only gold clauses (the stricter set reported). The
prompts' hashes (`PROMPTS_SHA256`): revised (v1)
`8c50e3106feeb35561bee7f2976757b559280d36d6dc3aedd4f1eb79c3f513ea`, S24o's question
`0927ca6bf5e61520261e89ce0b956aa1e2f73f6b36b8f11aa31dc6eaa262e492`.

**The rule in counts.** Both floors are met (22 ≥ 10, 113 ≥ 40), so the verdict is decided by
the shares: **"fit as a screen" at 17 or more of 22 caught** (17 × 23 = 391 ≥ 17 × 22 = 374;
16 × 23 = 368 is not) **and 11 or fewer of 113 flagged** (0.097; 12 is 0.106); "catches, but
flags too many" at 17 or more caught and 12 or more flagged; **"misses" at 9 or fewer caught**
(9 × 23 = 207 ≤ 10 × 22 = 220; 10 × 23 = 230 is not); 10 to 16 is "partial". Here the 17/23
and 11/15 shares give the same fit cut-off (17); they differ at 10 caught, "partial" under this
rule and "misses" under S24p's 7/15. 17 of 22 has an exact 95% interval of 0.55 to 0.92; 11 of
113, 0.05 to 0.17. The 22 fall on 16 questions and 14 of them are gemma3:4b's, so the real
uncertainty is wider and the result leans on one generator. Treating answers as independent,
at a true catch rate of 0.8 the chance of at least 17 of 22 is 0.73; at 0.7, 0.31; at S24p's
0.61, 0.09. At a true flag rate of 0.067 the chance of at most 11 of 113 is 0.92; at 0.079
(v1's dev rate), 0.82; at 0.10, 0.54.

Nothing in Part 1 changed. The only code change with this part: the two `PROMPTS_SHA256`
values and the tests that pin these counts.
