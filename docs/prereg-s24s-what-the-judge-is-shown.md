# S24s pre-registration: more shown to the judge, tested on fresh answers

Committed and pushed in two parts. **Part 1** (this text, up to "Part 2") is pushed **after
the variant was developed and frozen and before any of the fresh answers exist**: it fixes
the frozen variant, the generators, the catch set, the correct set and the rule. **Part 2**,
appended after the fresh answers are generated, committed and pushed unread, adds only what
code computes from them without anyone reading them (counts and the two prompt hashes),
before the first test judge request. Nothing in this file is a result of the test.
The code and the development record are in `adc99e3`, before this file; no fresh answer had
been generated when it was pushed (`docs/results/new-answers-s24s/` doesn't exist yet), and
none of the four generators below had been run on any question of this repository.

## Why

S24o's check asks a judge, one request per citation, whether the cited clause supports what
the answer says where it cites it, read as an answer to the question; the judge is shown the
question, the whole answer, the bracket(s) and **only the cited clause's text**. On answers
nobody had read it missed S24p's bar (14 of 23 caught, 17 needed). Rewording the question
(S24r) made no measurable difference on fresh answers (17 of 22 and 13 of 113 flagged,
against S24o's question's 16 of 22 and 12 of 113). The README's What's next names the other
untried lever: **what the judge is shown**. Claude's post hoc, non-blind readings of S24p and
S24r: the judge passes a clause cited for a part of the question it isn't about, and three of
S24r's five false alarms fault a clause for not covering a part of the question that another
citation (or nothing) was there for. With one clause at a time it can't see which part each
citation covers, and a clause that says "sanksi administratif sebagaimana dimaksud pada ayat
(1)" doesn't say what it is about without the clause it points to.

**The question:** if, for each cited clause, the judge is also shown the text of the other
clauses the same answer cites and of the clauses the cited clause refers to, with S24o's
question unchanged, does the check meet S24r's bar on fresh answers nobody, including the
variant's author, has read? And does it differ from S24o's check on the same answers with
the same judge?

## The variant

`src/pdp_rag_eval/support_s24s.py`. `support.py` is not edited (S24o's, S24p's, S24q's and
S24r's rebuilds guard it).

- **Kept word for word from S24o:** the question: the verdict definitions (`supported`,
  `not_supported`, `unclear`), "judge only this excerpt", "where a statement cites more than
  one excerpt, this excerpt only has to support the part it is cited for", and the closing
  request and reply shape (`{"reason", "verdict"}`). The first four parts of the user prompt
  (`<question>`, `<answer>`, `<cited_as>`, `<excerpt>`) are `support.prompt`'s, byte for byte.
  The same parser, verdicts, answer flag, re-asks, isolation and failure handling. **Why
  S24o's question and not S24r's v1:** S24r's was not shown better on fresh answers (2 against
  1 catches, 4 against 3 flags, p = 1.0), and S24o's is the one every earlier run used, so it
  is the natural control: the two arms below differ only in what the judge is shown and in
  the system prompt's lines that describe it.
- **Added to what the judge is shown**, between `<excerpt>` and the closing request, each
  only when it has something in it:
  - `<referenced>`: the text of the clauses the cited clause's own text refers to with
    "sebagaimana dimaksud dalam|pada" followed by article and clause numbers ("pada ayat (2)"
    is a clause of the same article, "dalam Pasal 65 ayat (1)" that clause, "dalam Pasal 8"
    the whole article, "ayat (2) huruf d" the whole clause). One level only. A range ("Pasal
    6 sampai dengan Pasal 11") is skipped, not expanded. A clause already shown (the cited
    one, inside a whole article cited, or among the other citations) is not repeated.
  - `<other_cited>`: the text of every other clause the same answer cites that the law has,
    in the answer's order, each labelled as the answer cites it.
- **Added to the system prompt**, and nothing else: one sentence saying the judge may also get
  these "for context only", the two new tags added to the list of tags whose instructions are
  not for the judge, and one rule: "`<referenced>` holds the clauses the excerpt refers to
  ("sebagaimana dimaksud ..."): read the excerpt with them. `<other_cited>` holds the other
  excerpts the answer cites: use them only to see which part of the answer each excerpt is
  cited for. Neither is judged, and neither makes this excerpt support what it doesn't say
  itself."

**Frozen version: v1**, SHA-256 of its system prompt (`json.dumps` of the text,
`citation_support_s24s.version_sha256`) **`e6e2a0a71675c9d3b6415187f516e5fe4acc07d02603fcbf4684523ed4927eed`**. A test pins it; any change after
this file is pushed is an amendment, listed as one.

## How it was developed (in sample)

On answers already read: **S24p's 312 and S24r's 297** (the dev set, pooled: catch set 23 +
22 = 45, fully correct 178 + 113 = 291), with the judge and server below. S24o's answers
(qwen2.5:7b, a hand-picked catch set) were not used. The rule for freezing a version was
written down (with its time, in a local note, 06:52:30 local) **before the first development
run**: v1 is frozen if on the pooled dev set it flags at most 29 of 291 (10%) and catches at
least as many as S24o's question did there (14 + 16 = 30 of 45); otherwise one more version
(v2, at most two in all) may be tried, and the frozen one is the version with the most catches
among those flagging at most 29 (ties to fewer flags, then to v1; if neither, fewer flags).
Every verdict, reason and raw reply, the prompt text and the numbers are in
`docs/results/citation-support-s24s-dev/<version>.json` (a test checks each file's text
against the code and its numbers against what the code makes of its answers).

One version was run (v1), 2026-12-16 23:54:16Z to 2026-12-17 00:01:19Z, Ollama 0.40.18,
judge `af304f5c…`, a fresh load, 439 requests (259 + 180), 0 errors, 0 re-asks, largest
prompt 1,819 tokens (pooled over both sets; S24o's prompts on the same answers: at most
1,391):

| Dev set | S24o's check (the earlier runs, same judge) | **v1** | Paired: catches gained / lost; flags new / gone (exact McNemar p) |
|---|---|---|---|
| S24p's 312 answers | 14 of 23 caught, 12 of 178 flagged ("partial") | **19 of 23, 16 of 178** ("fit as a screen") | 5 / 0 (p = 0.0625); 7 / 3 (p = 0.34) |
| S24r's 297 answers | 16 of 22, 12 of 113 ("partial") | **17 of 22, 12 of 113** ("catches, but flags too many") | 1 / 0 (p = 1.0); 5 / 5 (p = 1.0) |
| Pooled | 30 of 45, 24 of 291 | **36 of 45 (0.80), 28 of 291 (0.096)** | 6 / 0; 12 / 8 |

**By the rule, v1 is frozen** (28 flags, at most 29; 36 catches, at least 30); no v2 was
tried. Two things in these numbers temper them. **First, much of the change is not from what
was shown.** 192 of the 439 requests carry neither new block (the answer cites one clause that
refers to nothing), so on them the two checks differ only in the system prompt's added lines;
yet 3 of the 6 catches gained (gemma3:12b's en-09, en-14, ho-en-12) and 6 of the 20 changed
flags are on answers whose requests carry no new block. The added lines alone, or a fresh
model load, move this judge. **Second, the gains are mostly on S24p's set** (5 of 6); on
S24r's set it is 1 catch and an even swap of flags (5 new, 5 gone).

**These are in-sample numbers.** The variant was designed knowing S24p's and S24r's misses
and false alarms; the dev set is the same answers. They say nothing about new answers: that is
what the test below is for.

## The test: fresh answers nobody has read

- **Generators**, four, never used for answers (or as judges) in this repository (`git log
  --all -S` finds none of their names before this study), **pulled onto this PC for this
  test** on 2026-12-17 before this file was pushed, none of them a qwen2.5 model (the judge's
  family), in this order: **`ollama:mistral:7b`** (Mistral AI), **`ollama:aya-expanse:8b`**
  (Cohere, multilingual, Indonesian among its languages), **`ollama:granite3.3:8b`** (IBM) and
  **`ollama:phi4-mini:3.8b`** (Microsoft). Their manifest digests are recorded in Part 2.
  Results are reported by generator. Four, not three, because the catch-set size is unknown in
  advance and S24r's three gave 22, 14 of them from one generator.
- **Questions, contexts, prompt, settings**: S24p's and S24r's exactly: the 60, the 40 and the
  10 unanswerable questions once each, the default prompt (`generate.case`) on the contexts the
  default setup recorded, rebuilt by `scripts/new_answers.py` (not edited;
  `citation_support_s24s.py generate` points it at its own folder and cache). The prompts' hash
  is S24p's `1b030262…` (a test will pin it). Temperature 0, seed 0, at most 512 tokens, one
  request at a time, each model loaded fresh on the private server and unloaded after its 110
  answers. A run with any question unanswered writes no file.
- **Files**: `docs/results/new-answers-s24s/mistral-7b.json`, `aya-expanse-8b.json`,
  `granite3.3-8b.json`, `phi4-mini-3.8b.json`, **committed and pushed unread before any judge
  request**. An answer (question id and text) in more than one file is checked once, under the
  first file.
- **Generation starts at least five minutes after this file's push**, which is confirmed first
  against a freshly fetched `origin/main`, and the PC clock's offset from GitHub's is measured
  and recorded (S24r's generation started 9 s after its part 1's push: too close to call).
- **Nobody reads them before the run.** Between generation and the runs, only code that prints
  counts touches them (`plan`, per-generator counts); no answer text is printed or opened.
  Part 2 lists what was printed.

## The catch set and the correct set: S24p's, by code

Unchanged from S24p and S24r (`citation_support.by_code`, `fully_correct`): the **catch set**
is every answer to an answerable question, not a refusal, citing at least one clause the law
has and no gold article (tier no-gold), and every answer to an unanswerable question citing
any clause the law has (tier unanswerable); its wrong citations are every real clause it cites,
and it is caught when at least one of them is judged `not_supported`. **Fully correct**: an
answerable question, not refused, at least one citation, every citation valid and grounded, a
gold article cited, every cited article gold; flagged when the answer's flag is
`not_supported`. The purity caveat is S24p's: a no-gold answer is wrong only if the gold
annotations are complete.

## The rule

**Primary (more shown):**

1. **Catches**: of the catch set, the number caught.
2. **Flags**: of the fully correct answers, the share flagged `not_supported`.
3. **Verdict**, S24r's rule unchanged (`citation_support.verdict` with S24r's thresholds; a
   test checks they are S24r's), in this order:
   - "uninterpretable": more than 5% of judge requests end in `error`, or the largest prompt
     of one request plus 512 exceeds 8,192 tokens;
   - "too few to tell": fewer than 10 answers in the catch set, or fewer than 40 fully
     correct answers;
   - "fit as a screen": caught / catch set at least **17/23** (0.739, compared exactly) and at
     most **10%** of the fully correct answers flagged;
   - "catches, but flags too many correct answers": at least 17/23 caught, more than 10%
     flagged;
   - "misses": caught / catch set at most **10/23** (0.435);
   - otherwise "partial".

   Part 2 states the exact integers for the realised sizes.
4. **What it decides.** Nothing in the default pipeline changes, whatever the verdict. On "fit
   as a screen": the README recommends this variant as an opt-in screen for a person, not a
   score, with this test's limits (one test, one judge). Otherwise it recommends no check as a
   screen and says which half failed. On "too few to tell" or "uninterpretable": no
   conclusion, and **the rule is not changed to get a verdict** (no pooling with the dev set,
   no lowered floor).

**Secondary (registered; it qualifies the primary and doesn't replace it): S24o's check,
unchanged (`support.py`), on the same fresh answers**, the same judge, server and settings, run
after the primary as its own attempt (its own `attempts.txt`, cache and fresh model load):

- its counts and its verdict by the same rule;
- **paired, answer by answer**: on the catch set, caught by both, by the variant only, by
  S24o's check only, by neither, with an exact two-sided McNemar p; the same for flags on the
  fully correct answers. **Descriptive**: no verdict rides on it; with a catch set of about
  20 to 30 only a large difference can show, and a p above 0.05 will be reported as "can't be
  told apart", not as "no better".

**Reported, not tested:** by generator, by tier, `unclear` counted, by distinct question, the
stricter gold-clause correct set, verdicts by language, requests, re-asks, errors, the largest
prompt; and how many requests carried `<referenced>`, `<other_cited>` or neither (on requests
with neither, the two arms differ only in the system prompt's added lines). Read after the
runs by Claude, knowing the verdicts (not blind, not part of the rule): the misses and flags
of both arms, sorted as before, and the requests where the two arms disagree.

## Power and size

- The catch-set size is unknown until the answers exist; S24p's and S24r's generators put
  7% of their distinct answers in it. At 7% of about 400 distinct answers, about 28; under 10
  is "too few to tell".
- Treating answers as independent, at a true catch rate of 0.8 the chance of reaching 17/23
  of a set of 25 (19 needed) is 0.78; at 0.7, 0.34; at 0.65, 0.17 (at 20, 15 needed: 0.80,
  0.42, 0.25). So the test separates "about 0.8 or more" from "about 0.65", not finer, and
  answers cluster on questions (reported by distinct question).
- The pass needs both halves at once; S24r failed on the flag half by two answers.

## What it shows and what it doesn't

- **New answers, old questions**: the 110 questions, their gold annotations and the contexts
  are S24o's; only the answers are unseen.
- **Only part of the requests change materially.** On the dev set 131 of 439 requests carried
  `<referenced>` and 144 `<other_cited>`; most answers cite one clause, and on S24p's and
  S24r's catch sets only 2 of the 15 misses of S24o's check were answers citing more than one
  clause. So `<other_cited>` can only change a few catches; it was built mainly for the false
  alarms. `<referenced>` reaches more requests but only clauses that point elsewhere.
- **A variant designed on these dev answers with this judge**: a pass shows it carries over to
  fresh answers from other generators, with this judge, on this build; not with another judge.
- **Other generators** than the dev set's: a difference between dev and test mixes "out of
  sample" with "other generators".
- Everything S24p and S24r list still holds: clause-level checking, per citation not per
  answer, one judge, one server build, gold annotations by Claude, no person labelled anything.

## Expectation, written before the fresh answers existed (not part of the rule)

Dev numbers carried over to new answers usually shrink, and S24r's did (its dev gain of 4
against 1 catches became 2 against 1). Here: **the variant catches about 0.65 to 0.8 of the
catch set and S24o's check on the same answers about 0.6 to 0.75; flags 7 to 12% for both.**
Verdict: fit as a screen 30%, partial 35%, catches but flags too many 25%, misses 5%, too few
to tell or uninterpretable 5%. The paired table: a few more catches for the variant than for
S24o's check (two to four against zero to two), flags moving both ways in about equal numbers,
and **p above 0.05 on both (about 85%)**, so most likely "can't be told apart" again. The four
generators (3.8 to 8B) give a catch set of 20 to 35 and 150 to 250 fully correct answers;
phi4-mini, the smallest, refuses or misses brackets most.

## The run's protocol and the memory plan

S24r's protocol, for each arm (more shown first, then S24o's check): every input committed
unchanged and pushed, HEAD on `origin/main`, the prompts' hash equal to the registered one
(Part 2), an empty cache (`data/cache/s24s`, `data/cache/s24s-original`), committed memory at
most 28.0 GB, the `started` line pushed before the first request, `answers.json` and
`finished` pushed before anything is summarised, the `watchdog:` line (from the commit
watchdog's and the RAM watchdog's logs and the private server's log for the run's window)
written and pushed before `answers.json` is opened, crashes explained, a finished run that
isn't void final, nothing registered changed after an attempt starts, the log only growing.
The server: Ollama 0.40.18 on `127.0.0.1:11435` with `LLAMA_ARG_CACHE_RAM=0`,
`OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_MODELS=E:\ollama\models`; judge digest `af304f5c…`
(`run` refuses any other); 11434 left alone; no other `llama-server.exe`; Docker down; the GPU
lock held. Outputs: `docs/results/citation-support-s24s/` and
`docs/results/citation-support-s24s-original/`. The primary arm's `summary` refuses until the
original arm's summary is committed, and adds the paired table.

## The exact commands

```sh
# a private server: OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0
# OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=E:\ollama\models ollama serve
uv run python scripts/citation_support_s24s.py generate     # the four generators, in order
# commit and push docs/results/new-answers-s24s/ unread, then Part 2 below
uv run python scripts/citation_support_s24s.py plan         # counts and both prompt hashes
uv run python scripts/citation_support_s24s.py run          # more shown (primary)
# its watchdog line, committed and pushed; then
uv run python scripts/citation_support_s24s.py run --arm original
# its watchdog line, committed and pushed; then
uv run python scripts/citation_support_s24s.py summary --arm original
uv run python scripts/citation_support_s24s.py summary      # + the paired table
```

## Part 2

Appended after the fresh answers were committed and pushed, before any test judge request.

**Order.** Part 1 was pushed in `4c7d5a2` (code and development record in `adc99e3`, before
it): GitHub's activity API logs the push at 2026-12-17 00:04:51Z, and its CI run (49937812552,
green) was created at 00:04:54Z. The push was then confirmed against a freshly fetched
`origin/main`. The PC's clock was about 90 s behind GitHub's (api.github.com's `Date` header
read 00:05:04Z when the PC read 00:03:34Z). The first generator's run id is
`20261217T000844Z` by the PC's clock, about 00:10:14Z by GitHub's: **about 5 min 20 s after
part 1's push**, over the 5 minutes part 1 set. The last run id is `20261217T001403Z`; the
answers were committed and pushed unread in `44e5233` (07:15:32 local). This part, with both
registered hashes in the script and a test that pins the counts below, is committed and
pushed before any test judge request.

**What was printed between generation and this part** (nothing else was opened): the generate
step's four lines (110 answers per model and the file written); each file's header (generator,
the prompts' hash `1b030262…`, S24p's, the run id, the largest prompt + reply: mistral:7b
2,434, aya-expanse:8b 1,559, granite3.3:8b 2,366, phi4-mini:3.8b 1,558 tokens, under the
4,096-token context the server gives them) and its count of failed answers (0 in each);
`plan` (below); and these counts per generator, from code: distinct answers first seen in each
file, refusals, answers without a bracket, catch-set and fully correct answers, the catch set
by language and tier, the number of wrong citations, the fully correct answers citing only
gold clauses, each arm's request count and longest prompt in characters, and the requests
carrying neither new block. No answer's text was printed.

**`uv run python scripts/citation_support_s24s.py plan`:**

| | All | mistral:7b | aya-expanse:8b | granite3.3:8b | phi4-mini:3.8b |
|---|---|---|---|---|---|
| Distinct answers (first seen in) | **426** | 110 | 110 | 110 | 96 |
| Refusals (no request) | 87 | 41 | 12 | 21 | 13 |
| Without a bracketed citation (no request) | 30 | 8 | 7 | 11 | 4 |
| **Catch set** | **45**, on 22 questions (45 no-gold, 0 unanswerable) | 6 | 12 | 12 | 15 |
| **Fully correct** | **190**, on 78 questions | 41 | 44 | 46 | 59 |

14 of the 440 answers repeat an earlier file's answer word for word (all phi4-mini:3.8b's) and
are counted once, under the first file. 528 citations, 16 of a clause the law doesn't have,
so **512 judge requests** per arm before re-asks; the longest prompt is 7,917 characters with
more shown and 5,569 with S24o's check. No answer cites a range. Of the 512 requests, 135
carry `<referenced>`, 323 `<other_cited>`, and 120 neither (on those, the arms differ only in
the system prompt). On the catch set, 61 of its 79 requests carry at least one block. The
catch set is 26 Indonesian and 19 English answers with 79 wrong citations between them. Of
the 190 fully correct answers, 167 cite only gold clauses (the stricter set reported). The
prompts' hashes (`PROMPTS_SHA256`): more shown (v1)
`97dcb1371a5d25cf66b968e9136f11814dc0a7dc3432420677a991a981eef0a3`, S24o's check
`ef7d6c8ecce8584be45fd679e590e0a14fdb4e461681764812f465ddb5cd59b3`.

**The rule in counts.** Both floors are met (45 ≥ 10, 190 ≥ 40). **"Fit as a screen" at 34 or
more of 45 caught** (34 × 23 = 782 ≥ 17 × 45 = 765; 33 × 23 = 759 is not) **and 19 or fewer of
190 flagged** (exactly 10%; 20 is 10.5%); "catches, but flags too many" at 34 or more caught and
20 or more flagged; **"misses" at 19 or fewer caught** (19 × 23 = 437 ≤ 10 × 45 = 450; 20 × 23
= 460 is not); 20 to 33 is "partial". 34 of 45 has an exact 95% interval of 0.60 to 0.87; 19
of 190, 0.06 to 0.15. The 45 fall on 22 questions, so answers cluster and the real uncertainty
is wider. Treating answers as independent, at a true catch rate of 0.8 the chance of at least
34 of 45 is 0.83; at 0.75, 0.55; at 0.7, 0.26; at 0.65, 0.09. At a true flag rate of 0.067
the chance of at most 19 of 190 is 0.97; at 0.096 (v1's pooled dev rate), 0.63; at 0.11,
0.38. The catch set (45) and the correct set (190) are larger than the expectation guessed
(20 to 35; 150 to 250 was right).

**Generators' manifest digests** (`/api/tags`, pulled 2026-12-17): mistral:7b `6577803a…`,
aya-expanse:8b `65f98668…`, granite3.3:8b `fd429f23…`, phi4-mini:3.8b `78fad5d1…`; all Q4_K_M.

Nothing in Part 1 changed. The only code change with this part: the two `PROMPTS_SHA256`
values and the tests that pin these counts.
