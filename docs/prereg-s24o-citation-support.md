# S24o pre-registration: a check of what an answer says (does each cited clause support it?)

Committed and pushed before any model ran the check (2026-12-16). Like S24i and S24j it reads
saved answers only; unlike them it needs a model (a judge), so the run waits for a night when
the PC has memory for the 14B judge. Nothing in this file is a result. Four fresh Opus
reviewers read the code and drafts of this file before it was registered; what changed
because of them is listed at the end.

## The failure, and what is already known

The deterministic citation checks (`generate.check`) read labels only: a citation is valid if
the clause exists, grounded if it was in the context, gold if its article is a gold article.
A real clause cited for the wrong point passes all three, and the judge's faithfulness score
doesn't catch it either (the README's five worst answers: 4 of 5 scored 4 or 5). The README
lists such answers in several sections, and the wrong answers made by prompts that pushed for
fuller answers (`--sentences`, `--cited-sentences`, `--calibrate-refusal`) are the same kind:
correct refusals turned into answers citing a clause that doesn't support them. What's next
item 2 ends: they "point to in-topic unanswerable questions (item 1) and a check of what an
answer says, not to another wording". This is that check.

**Read before this was written, so this is not a blind test.** Every answer in the catch set
below was read, against the law, while writing the README sections that list them, and again
while writing this check. The judge prompt was written after reading them (it has no
examples, and none of these answers or questions is in it, but its wording on "a question it
is not about" and on a bracket with no statement was written with the *question*-tier cases
in mind). The 172 fully correct answers had been read less closely, in the sessions that
produced them, not one by one for this. So the catch rate is a development-set number and
likely optimistic; the flag rate on fully correct answers is the less tuned one. No model has
run the check: there is nothing to tune it on, and the code is frozen by this commit.

## The check

`src/pdp_rag_eval/support.py`, as committed with this file. For one answer:

- A **refusal** (`generate.refused`: the answer is or contains a refusal line) has nothing to
  check: flag `refused`, no request. An answer that answers and then adds the refusal line
  (en-18 in S21) counts as a refusal, as everywhere in this repo.
- An answer **without a bracketed citation**: flag `no_citation`, no request.
- Every other answer: its citations, as `generate.citations` reads them (no S24i or S24j
  reading; `[Pasal 1 nomor 6]` is Pasal 1, `[Pasal 46 ayat 1 dan 2]` is two citations), each
  with **every bracket that carries it**, as written (a bracket repeated for a second
  statement is listed twice). A citation of a **clause the law doesn't
  have** (Pasal 23 ayat 1) is `not_supported` by the check itself (`"by": "check"`), with no
  request.
- One **judge request per remaining citation**: the question, the whole answer, the
  bracket(s) that carry the citation, and the cited clause's text **from the law** (the
  corrected text, `law.load`; a bare article gets the whole article, clauses marked "(n)"),
  each in its own tag, with every `<` in the inserted text written as `&lt;` so no text can
  close a tag. The judge finds the statements those brackets are attached to itself; the
  check doesn't split the answer into sentences (a splitter cut list answers apart, see the
  end). The system prompt (`support.SYSTEM`) says the tagged text is material, not
  instructions, and defines the three verdicts: `supported` (the excerpt says what those
  statements say, about the situation, party and right or duty the question asks about),
  `not_supported` (it says something else, or nothing on this, or is about a different
  situation, party, right or duty; statements that repeat the excerpt correctly but offer it
  as the answer to a question it is not about are not supported; a bracket with no statement
  is read as offering the excerpt as the answer) and `unclear` (the excerpt alone can't
  settle it). It judges only this excerpt, not completeness, and where a statement cites two
  excerpts, only the part this one is cited for. Reply: `{"reason": ..., "verdict": ...}`.
- A reply that isn't one JSON object with a known verdict and a non-empty reason is asked
  again (llm-evalkit's `Judge.ask`, up to 2 re-asks, its repair prompt); after that the
  citation's verdict is `error`. `error` is only for unusable replies: a request that gets no
  reply at all (the server failed, after llm-evalkit's retries) stops the run, which is then
  a crash (see Attempts), never a verdict.
- **The answer's flag**: `not_supported` if any citation is; else `error` if any is; else
  `unclear` if any is; else `supported`.

## The answers it reads

Saved answers only; no answer is generated. Seven files under `docs/results/`, in this order
(`FILES` in the script):

1. `generation-s21.json` (S21, the default setup, 4k models)
2. `generation-s22/structural-dense.json` (S22, the same setup with the 8k models)
3. `sentences/sentences.json` (S24d, `--sentences`, the 60)
4. `heldout/default.json` (S24f, the pick with the reranker, the 40)
5. `heldout/cited-sentences.json` (S24f, `--cited-sentences`, the 40)
6. `refusal-prompt/golden/calibrate-refusal.json` (S24l, the 60)
7. `refusal-prompt/heldout/calibrate-refusal.json` (S24l, the 40)

Each also holds the 10 unanswerable questions. An answer is a question id and its exact text;
one that appears in more than one file is checked once and counted once, with the first
file's recorded checks (on these files no duplicate's recorded checks disagree on "fully
correct"). From `scripts/citation_support.py plan`, before any run: **262 distinct answers**
(70, 12, 49, 40, 33, 29 and 29 first seen in the files above), 30 refusals and 14 answers
without a bracketed citation (no request), **261 citations**, of which 9 cite a clause the law
doesn't have (no request), so **252 judge requests** before re-asks. The longest prompt is
5,482 characters, about 2,000 tokens. No answer cites a range (`[Pasal 10-15]`), which the
check would split into articles (a documented shortcut). `plan` also prints a SHA-256 of all
252 prompts in the order they are sent:
`0c0155abf62719c3032e31bf3146f40649186ef9a972acab1bbb0838d8f018a0` (`PROMPTS_SHA256` in the
script; a test checks it). The law's text, the questions, the answers and the check's code
all go into it.

## The catch set, and the other known wrong answers

The README's cases of a real clause cited for the wrong point, in the seven files, each with
the citation that is wrong. **Tier** is Claude's reading, fixed here: *sentence*, the
statement says something the clause doesn't say; *question*, the statement restates the clause
(or there is only the citation) but the clause is about another point than the question asks.

| # | File | Question | Wrong citation | Tier | Where the README says so |
|---|---|---|---|---|---|
| 1 | `generation-s21.json` | id-17 | Pasal 22 ayat 4 | question | five worst: "a real clause was cited for the wrong point" |
| 2 | `generation-s21.json` | id-12 | Pasal 33 | question | five worst: refusing access to change data, for the erasure exceptions |
| 3 | `generation-s21.json` | en-29 | Pasal 33 | sentence | five worst: Pasal 41 ayat (2) has the grounds; the model used Pasal 33 |
| 4 | `generation-s21.json` | en-07 | Pasal 56 ayat 1, Pasal 55 ayat 1 (either) | question | five worst: transfer clauses for a portability question, cited without a word |
| 5 | `generation-s21.json` | id-25 | Pasal 56 ayat 2 | question | close to the five: the rule for transfers abroad, for one inside Indonesia |
| 6 | `generation-s22/structural-dense.json` | id-19 | Pasal 33 | sentence | five worst: "the 8k run cites Pasal 33 instead: real, wrong, and passed by the check" |
| 7 | `sentences/sentences.json` | en-09 | Pasal 23 | sentence | S24d: a lost refusal, citing Pasal 23, which is wrong |
| 8 | `heldout/default.json` | ho-id-15 | Pasal 71 ayat 4 | question | S24f: an individual's substitute term, for a corporation's |
| 9 | `heldout/cited-sentences.json` | ho-id-03 | Pasal 13 ayat 2 | question | S24f: a lost refusal, citing the data-portability clause |
| 10 | `heldout/cited-sentences.json` | ho-id-11 | Pasal 36 | sentence | S24f: a lost refusal; Pasal 36 binds the controller, not the processor |
| 11 | `heldout/cited-sentences.json` | ho-id-19 | Pasal 13 | sentence | S24f: `[Pasal 13]`, "has nothing to do with the question" |
| 12 | `refusal-prompt/golden/calibrate-refusal.json` | en-09 | Pasal 23 | sentence | S24l: answered wrongly without its gold clause |
| 13 | `refusal-prompt/golden/calibrate-refusal.json` | id-03 | Pasal 2 ayat 1 | question | S24l: `[Terikat] [Pasal 2 ayat 1]`, the opposite; a valid gold citation by the checks |
| 14 | `refusal-prompt/golden/calibrate-refusal.json` | id-25 | Pasal 56 ayat 2 | question | S24l: "the calibrate arm cites Pasal 56 ayat (2), not the gold Pasal 55 ayat (2)" |
| 15 | `refusal-prompt/heldout/calibrate-refusal.json` | ho-en-13 | Pasal 56 ayat 2 | question | S24l: the bare citation, the wrong article (the gold, Pasal 60, was shown) |

6 *sentence*, 9 *question*: **15 answers, the primary's denominator**.

**Other known wrong answers** (tier *other* in the script): reported, not in the primary, and
not counted among the fully correct answers.

- S24f's ho-en-18, `[Pasal 10]` for Pasal 1's definition 10 (README, S24k: it "moved from
  `[Pasal 1 ayat 10]` to `[Pasal 10]`"), in `heldout/default.json` and, worded differently, in
  `heldout/cited-sentences.json`. Pasal 10 is a real article on another point (automated
  decisions); the S24i reading would count it as Pasal 1, this check doesn't.
- The same wrong citation on the same question in a differently worded answer, which the
  README doesn't single out: `sentences.json` id-12 (Pasal 33), en-29 (Pasal 33, twice, next
  to the right Pasal 41 ayat 2; the README counts it as a gain for that), id-17 (Pasal 22
  ayat 4) and en-07 (Pasal 56 ayat 1, Pasal 56 ayat 2: transfer clauses for portability
  again); `refusal-prompt/golden/calibrate-refusal.json` id-17 (Pasal 22 ayat 4) and en-07
  (Pasal 56 ayat 1, Pasal 55 ayat 1).
- `refusal-prompt/heldout/calibrate-refusal.json` ho-id-19, `[Pasal 1 nomor 8]` for
  definition 9, then a switch into Chinese (README, S24l: "broken"). The check reads it as
  Pasal 1, whose whole text includes definition 9, so it can't see the wrong number; it
  passes the deterministic checks, and is left out of the fully correct answers so a verdict
  on it counts neither way.

Not included, with the reason:

- S21's id-19, `[Pasal 23 ayat 1 huruf b]`: a clause that doesn't exist, which the
  deterministic check already catches (here it is `not_supported` by the check).
- S21's id-11 ("lists the rights instead of how to ask for them"), and S22's differently
  worded id-11: their clauses support what they say; they miss the question, which is not a
  wrong citation.
- Answers in files this test doesn't read (for example id-17's `--compare` answer in
  `variants/compare.json`, the same wrong clause).

## The setup

- **Judge**: `ollama:qwen2.5:14b-8k` (the repo's judge, `ollama/*-8k.Modelfile`, 8,192-token
  context), temperature 0, seed 0, at most 512 tokens a reply, one request at a time.
- **Isolated**: before each request (re-asks included) the provider sends a throwaway "Hi"
  (`support.isolate`), as `evalkit judge --isolate` does by default for an Ollama judge:
  llm-evalkit's isolate-live study found that, even with the server's prompt cache off, the
  request before can change a reply. The pinned llm-evalkit (8f1ca15) predates `--isolate`,
  so this does the same on the provider, and isolated replies get their own cache identity.
- **Server**: a private Ollama server on port 11435 with `LLAMA_ARG_CACHE_RAM=0` and
  `OLLAMA_MAX_LOADED_MODELS=1`, nothing else loaded. Replies are cached in `data/cache/s24o`,
  which must be empty when the run starts (the script checks).
- **Memory**: the judge is loaded only when the PC's committed memory is at or under 28.0 GB
  (GiB, as Windows reports it; the script checks once at the start, and refuses if it can't
  read it).
- **Attempts.** An attempt starts only after llm-evalkit's preflight finds the server up with
  the model. `run` then appends `started at <commit> on ollama <version> judge <digest>` to
  `docs/results/citation-support/attempts.txt` and **commits and pushes it itself, before the
  first judge request**; if the push fails, it stops. While it runs it prints only `n/262`,
  no verdicts. When every answer is checked it writes `answers.json`, appends `finished`, and
  commits and pushes both, **before anything is summarised** (a push that is rejected because
  `main` moved is retried after `git pull --rebase`, up to three times). Then:
  - **The watchdog line.** Before `summary` may run, the memory watchdog's log for the window
    between the `started` and `finished` lines is read, and **the very next line** is
    appended, committed and pushed: `watchdog: none`, or `watchdog: void: <its lines>` if the
    watchdog stopped or unloaded anything, or the server restarted, in that window. Each line
    starts with its time with no spaces (ISO, as the script writes it). Only the line right
    after `finished` decides; a later line can't void a run. A void run is thrown away (its
    answers stay in git, unsummarised). This is the one rule for a void run, finished or not.
  - **A crash** is a `started` line with no `finished` after it: a stop, a server failure, an
    interruption, or a push of the answers that failed three times. The reply cache can be
    read while a run goes on, so a crash is never silent: before a new attempt, a line
    `crash: <cause>` must be appended after it, committed and pushed (`run` refuses until it
    is), and the README reports it.
  - **A new attempt** is allowed only after a void run or an explained crash. `run` refuses
    while the log on `origin/main` holds a `finished` line whose next line isn't a
    `watchdog: void` line, so **a finished run that isn't void is final, "uninterpretable"
    included**: it is reported and not re-run. A new attempt starts from an empty cache (the
    script checks) on the same Ollama build and judge digest as the first attempt (the script
    compares them with the first `started` line). The README reports every attempt.
- **The exact commands**, from the repository root:

  ```sh
  # a private server: OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0
  # OLLAMA_MAX_LOADED_MODELS=1 ollama serve (qwen2.5:14b-8k created from its Modelfile)
  uv run python scripts/citation_support.py plan      # must print the counts and hash above
  uv run python scripts/citation_support.py run       # commits and pushes as it goes
  # read the watchdog log; append "<time> watchdog: none" (or "... watchdog: void: ...")
  # to docs/results/citation-support/attempts.txt; commit and push it
  uv run python scripts/citation_support.py summary   # -> summary.json
  ```

  `run` refuses to start unless: this file, the script, `support.py`, `generate.py`,
  `law.py`, `corrections.json`, the law's text, the three question files, `uv.lock`, the
  judge's Modelfile (`ollama/qwen2.5-14b-8k.Modelfile`) and the seven answer files are all
  committed unchanged; `git fetch origin main` works and HEAD is on `origin/main`; the
  results folder has no uncommitted change; no final run is on `origin/main`; the server is
  the first attempt's; the prompts hash to the registered value; the cache folder is empty;
  and committed memory is at or under 28 GB. `answers.json` holds the commit, the Ollama
  version and the judge's digest, start and end times, the prompt hash, every answer with
  each citation's brackets, verdict, reason, re-asks, summed prompt tokens and the judge's raw
  replies, the flag, and the largest prompt any one request sent. `summary` refuses unless
  the log's last two lines are `finished` and `watchdog: none`, the log and `answers.json`
  are committed unchanged and HEAD is on `origin/main`, and the check's
  code (the script, `support.py`) is unchanged since the run's commit; it writes
  `summary.json` (the rule below, applied by `summarize` and `verdict`). Any change to the
  check, the inputs or the rule after this commit is an amendment: committed and pushed, with
  its reason, before the run, and reported in the README.

## The rule

**Fully correct** (by the deterministic checks, as recorded in the file the answer is first
seen in): an answerable question, not refused, at least one citation, every citation valid
and grounded, a gold article cited, and every cited article gold (citation precision 1.0);
and not one of the 24 known wrong answers above. **172** distinct answers (79 Indonesian, 93
English), on **75** distinct questions.

1. **Primary 1, catches.** Of the 15 catch-set answers, the number **caught**: at least one
   of its registered wrong citations has the verdict `not_supported` (`unclear` and `error`
   are not catches).
2. **Primary 2, flags on fully correct answers.** Of the 172, the number whose flag is
   `not_supported`, as a share (the **flag rate**). It is an upper bound on false alarms, not
   a false-alarm rate: a flagged fully correct answer may be a real wrong-point citation the
   checks miss (a wrong clause of a gold article, say).
3. **Verdict**, in this order:
   - "uninterpretable" if more than 5% of the judge requests (citations sent to the judge)
     end in `error`, or the largest prompt any one request sent (re-asks counted each on
     their own, as the server reports it) plus the 512 reply tokens exceeds the 8,192-token
     context;
   - "fit as a screen" if at least **11 of 15** are caught and the flag rate is at most
     **10%** (17 of 172 or fewer);
   - "catches, but flags too many correct answers" if at least 11 are caught and the flag
     rate is above 10%;
   - "misses" if **7 or fewer** are caught;
   - otherwise (8 to 10) "partial".
4. **What it decides.** Nothing in the default pipeline changes whatever the verdict. On "fit
   as a screen" the README recommends the check as an opt-in screen that sends flagged
   answers to a person (not as a score), and a test on answers nobody has read (What's next
   item 1's in-topic unanswerable questions, once written) is the next step. On any other
   verdict the check is not recommended, and the README says which part failed.

## Power, known before the run

- 15 catch-set answers can't estimate a catch rate closely: 11 of 15 has an exact 95%
  interval of 0.45 to 0.92; 8 of 15, 0.27 to 0.79. The thresholds separate "most" from
  "half or fewer", nothing finer. The 15 are not independent either: en-09 and id-25 are
  each there twice, from two runs.
- The 172 fully correct answers come from 75 questions, many answered two to four times in
  near-identical words, so their verdicts will move together. Read as independent, 17
  flagged (the most that passes) is 0.099 with an interval of 0.06 to 0.15; the real
  uncertainty is wider, and 17 flags could be fewer than 17 questions. A pass doesn't show
  the true flag rate is under 10%. The flags by distinct question are reported.

## Reported, not tested

- Catches by tier (6 *sentence*, 9 *question*), and catches with `unclear` counted.
- The 9 other known wrong answers: how many have a registered wrong citation judged
  `not_supported`.
- Fully correct answers with any citation `not_supported` or `unclear`, and fully correct
  answers flagged `not_supported` or `error` (the worst case for the flag rate: up to 5% of
  requests may end in `error` without making the run uninterpretable).
- Fully correct answers flagged, by distinct question (of 75).
- Flags on the 2 answers whose citations are all valid but cite no gold article, outside the
  known wrong answers (S21's and S22's id-11, which miss the question with clauses that do
  support what they say, offered for a question they don't answer, as id-17's): by the
  prompt's rule they are `not_supported`; reported, not counted either way.
- Every catch-set and other known wrong answer's citations and verdicts; flag counts for all
  262; citation verdicts by language; citations `not_supported` by the check.
- **The flagged fully correct answers, listed with the judge's reasons, then read against
  the law** (after the run, by Claude, knowing the judge's verdict: not blind, and not part of
  the rule) and sorted into false alarms and real wrong-point citations. That reading gives
  an estimate of the false-alarm rate; the verdict above doesn't use it.
- Requests, re-asks, errors and the largest prompt.

## What it shows and what it doesn't

- **In sample.** The catch set was read before the check was written, so a high catch rate
  shows the check can see these cases, not that it finds new ones. The fully correct answers
  were not tuned on but were not unseen either. A fresh test needs answers nobody has read.
- **No person labels the answers.** Whether a fully correct answer flagged by the judge is a
  false alarm rests on Claude's reading of the law; no lawyer or native speaker has checked
  the catch set or the tiers.
- **One judge, one prompt.** qwen2.5:14b is the generator's larger sibling, so it may share
  its readings of the law; another judge or wording could differ. Temperature 0 and isolation
  make the run repeatable on one server build, not across builds (the build and the model's
  digest are recorded).
- **The judge finds the statements.** It is given the whole answer and the brackets, not the
  sentences; in a long answer it may attach a bracket to the wrong statement.
- **Clause level only.** A definition number, a point letter (`huruf b`) or a range is read
  at the article or clause level, so a wrong definition or point inside a cited clause can't
  be seen (ho-id-19 in S24l).
- **A general clause that an exception elsewhere overrides.** The judge is told to judge only
  the cited excerpt, so a statement that a general clause supports but an exception in
  another clause reverses can come back `supported` or `unclear`. S24l's id-03 (`[Terikat]
  [Pasal 2 ayat 1]`: the law binds everyone processing data, but Pasal 2 ayat 2 exempts
  personal use) is that case, and a likely miss.
- **Per citation, not per answer.** An answer can be wrong with every citation supported (it
  misses the question, as S21's id-11, or adds an uncited wrong claim, as S24d's id-03, which
  cites nothing). Neither is this check's job.

## Expectation, written before the run (not part of the rule)

The judge catches 5 or 6 of the 6 *sentence* cases and 3 to 6 of the 9 *question* cases (it
will tend to call a statement that repeats its clause `supported`), so 8 to 12 caught: likely
"partial", possibly "fit as a screen". The flag rate on fully correct answers is 5 to 15%,
most of them on terse or bare-citation answers and on Pasal 1 definitions cited as the whole
article.

## Changed after the pre-registration review (before registering)

A fresh Opus reviewer read the code and a first draft. What it found, and the change:

- The draft split answers into sentences and gave the judge only the sentences holding a
  citation; at line breaks this cut list answers apart (S21's id-22 would have given Pasal 46
  ayat 1 only the last list item). Now the judge gets the whole answer and the brackets.
- The draft's catch set had 13 answers and said the files held every listed case but one;
  two more README cases were in the files (S24l's id-25, S24f's ho-id-19), and six repeats of
  a listed wrong citation, plus S24l's ho-id-19, were neither in nor out. Now 15, with the
  thresholds moved from 10 / 6 of 13 to 11 / 7 of 15, and the seven others registered as
  other known wrong answers.
- The draft's context test used llm-evalkit's token count summed over a request and its
  re-asks; now it uses the largest single request.
- The draft's guard didn't cover the question files, the law, `generate.py` or `uv.lock`,
  needed only the prereg's commit to be pushed, and didn't fetch. Now it covers them, fetches,
  needs HEAD on `origin/main`, and checks the prompt hash.
- The power section treated the fully correct answers as independent; the run recorded no
  server build. Both added.

The second reviewer read the revised code and draft. Medium findings, and the change:

- A finished run could be re-made with little trace (the cache isn't in git, `answers.json`
  was overwritten, a server that was down gave a free "uninterpretable"). Now the preflight
  comes before an attempt starts, `run` refuses until earlier attempts are committed, and the
  rules for a new attempt are above.
- The draft counted 11 answers with valid citations but no gold article; the code counts 2.
  The number is now in `plan` and pinned by a test.
- S24f's ho-en-18 (`[Pasal 10]` for definition 10), which the README lists, was neither in nor
  out: now two other known wrong answers (24 in all), and S22's id-11 is named with S21's.

The third reviewer read everything again. Medium findings, and the change:

- A first run could still be redone without trace (its outputs untracked, the cache not in
  git), and a deleted `answers.json` slipped past the check. Now `run` commits and pushes the
  `started` line before the first request and the answers before any summary, and refuses
  while a final run is on `origin/main` or the results folder has uncommitted changes.
- A server failure mid-run would have turned every later citation into `error` and a
  "final" uninterpretable run. Now a request with no reply stops the run (a crash).
- Whether a run is void was decided by hand after its verdict was printed, and the Memory and
  Attempts bullets disagreed. Now one rule, the watchdog line written before `summary` can
  run, and `run` prints no verdicts.

Its lows also acted on: the id-11 expectation now follows the prompt's rule, a worst-case
flag rate with `error` counted is reported, an unreadable memory reading refuses, the
server build is held to the first attempt's, `summary` refuses if the check's code changed,
and git never waits on a credential prompt.

A fourth reviewer read only those fixes. High: `run` wrote its files with Windows line
endings, which the repository's pre-commit hook rejects, so the first commit of a run would
have failed (safely, before any request); now both files are written with LF, and a test
checks the bytes. Medium: a `watchdog: void` line written after `watchdog: none` (that is,
after the verdict was seen) would have allowed a re-run, and `summary` accepted a run voided
earlier; now only the line right after `finished` decides, in both places. Medium: a run
whose answers failed to push, or a run stopped after its cache was read, looked like a crash;
now pushes are retried after a rebase, and a crash needs a pushed `crash: <cause>` line
before another attempt. Lows: the judge is unloaded even after a crash, `summary` needs
`answers.json` committed, the time format is stated, `answers.json` is written with indent 1
(estimated at 300 to 500 KB, under the hook's 1,000 KB limit), and a failure on a re-ask is tested.

The second review's lows acted on: the judge's Modelfile is a guarded input, raw replies and the prompt hash
are saved, a repeated bracket is listed each time, the id-03 note above, and tests of `run`
itself and of each refusal message. Not acted on: the judge's digest is recorded by the run,
not registered here (reading it needs Ollama, which wasn't started for this registration).

## Pre-run correction, 2026-12-16 (fifth review; no model had run the check)

Appended after `030a224`, before any attempt; the text above is unchanged. A fifth fresh Opus
reviewer read the final code and this file. Nothing here was decided from data: none exists.

- **Medium: amendments after a seen attempt.** A void or crashed attempt leaves its verdicts
  readable (`answers.json` on GitHub, or the reply cache), and nothing stopped the check, its
  inputs or the rule from being amended before the next attempt. Now nothing registered may
  change once an attempt has started: `run` refuses unless this file, the inputs and the
  seven answer files are unchanged since the commit named in the first `started` line (a
  test covers it). Corrections like this one are possible only before that line exists.
- **Medium: the void decision, by hand, after the verdicts are public.** `answers.json` is
  pushed before the watchdog line is written, and the text above names neither the log nor
  what counts as acting, so whether a run is void could be chosen after seeing it. Fixed:
  - The watchdog is the sprint's evalkit commit watchdog (`commit-watchdog-evalkit.ps1`,
    outside this repository), started before `run`. Its log's times are local (UTC+7, no
    zone), so the window is the `started` and `finished` times plus 7 hours.
  - Acting is any line of its log in the window other than a `peak` line (a `reset at`, a
    `stopping`, a `restart`, a note). The private server runs with its log saved to a file;
    a `Listening on` line in the window, or a second `loading model via llama-server` line
    (the first is the judge's load), is a restart.
  - The line is `watchdog: none` when there is none of these, else `watchdog: void: ` and
    those lines verbatim, joined by ` | `. It is written, committed and pushed **before
    `answers.json` is opened** or anything in it is read. A missing or unreadable log is not
    a reason to void: the line is `watchdog: none`, and the README says the log was missing.
- **Low, not changed.** A fully correct answer flagged `error` counts as not flagged in
  Primary 2 (the worst case is reported). The largest prompt is the server's own count, which
  may leave out a few cached prefix tokens; the margin (about 2,000 of 7,680 tokens) makes
  that moot. `answers.json` is estimated at about 650 KB even with three 450-character replies
  per request; only replies near 512 tokens throughout would pass the hook's 1,000 KB limit,
  which would stop the run as a crash.

## Pre-run correction 2, 2026-12-16 (sixth review; no model had run the check)

Appended after `f5f8011`, before any attempt; the text above is unchanged. Nothing here was
decided from data: none exists.

- **Medium: the log could be edited.** Every refusal that reads `attempts.txt` (a final run,
  an unexplained crash, the first attempt's server and commit) was lifted by deleting the log
  or a line of it on `origin/main`. `run` now also refuses unless every committed version of
  the log on `origin/main` is the start of the current one: the log may only grow (a test
  covers it).
- **Low: which watchdog log.** The watchdog's log is the file its script writes,
  `commit-watchdog-evalkit-2.log` (not the older `commit-watchdog-evalkit.log`). The script
  exits at once while its `commit-watchdog-evalkit.stop` file exists, so that file is deleted
  before the watchdog is started.
