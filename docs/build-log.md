# Build log

**Ahmad: don't open this page until the S24u label sheet is downloaded.** It holds the README's
former text on the citation check, which the labelling page's "Keep it blind" list covers.

The session-by-session history: the reviews, the commits, and how each next step was chosen. It
was moved here from the README on 2026-12-25, word for word apart from link targets, so "this
README", "above" and "below" mean the README as it was then.

## The sessions after the first six

Two later additions came from overnight sessions on 2026-12-11: the two fixes for
wrong-point citations (their rule committed before any answer was generated; two fresh
reviews) and the routed-hybrid reading in What's next (computed from saved results; one
fresh review). On 2026-12-12 the full-sentences prompt followed the same pattern (its rule
committed before the variant existed). On 2026-12-14 a BM25 weight in the hybrid was chosen
on the 60 and tested on the 40, retrieval only (its rule committed first; two fresh reviews),
and Pasal 1's definition numbers, cited as articles and then as clauses, were read as Pasal 1
in the saved answers (each rule committed first; fresh reviews of each). That night a prompt
asking for `[Pasal 1]` was tested on the 60 and the 40 (its rule pushed before any model ran;
two fresh reviews). On 2026-12-15 a prompt that calibrates refusal was tested against a
control sentence on the 60 and the 40, and BM25 weights below 0.25, and on 512-word
windows, were chosen on the 60 and tested on the 40, retrieval only (each rule pushed before
any run; two fresh reviews of each, and a third of their fixes). The last fixes of each of
these had no reviewer of their own, so on 2026-12-15 two more fresh Opus reviewers read them
(the second round's fixes for the six sessions, and the last fixes from the routed hybrid to
the BM25 weights below 0.25), each given the findings the fix was meant to address. Every fix
held, but three counts in this README were wrong, each now corrected from its results file
(`54d276d`): 16 refusals, not 15; five of the twelve routed-hybrid comparisons with no
discordant question, not four; and which per-language BM25 choices came from the tie rule.
None changes a conclusion, and a fresh review of that commit found nothing of medium severity
or higher. A later pass fixed two low findings (`16445b1`): a citation range
expanded to 21 articles where the fix that bounded it says 20 (no saved answer cites a range
that wide, and both rescoring scripts rebuild their results byte for byte), and
`_ideal_dcg`'s docstring called its greedy ideal optimal, which it is not in general (on this
law's three chunkings and 100 questions it equals the exhaustive ideal). On 2026-12-16 a
check of what an answer says (does each cited clause support it?) was built and
pre-registered without running it (`1b6b056`, the registration `030a224`, pushed before any
model ran the check). Four fresh Opus reviewers read the code and the registration before
it was pushed, the last only the previous round's fixes; their findings (a sentence
splitter that cut list answers apart, README cases missing from the catch set, ways to
re-run after seeing a result, Windows line endings that the commit hook would have
rejected) are fixed and listed at the end of the registration. A fifth review, also before
any run, added a dated pre-run correction there: nothing registered may change once an
attempt has started, and whether a run is void is read from named logs before its answers
are opened. A sixth review, also before any run, made the attempts log append-only. The
check then ran once, the same morning, as registered: its start line, its answers, the
watchdog line and its summary were each pushed in that order (`e3314cb`, `98551ff`,
`3651c97`, `ec2835b`), and the README section on it was written afterwards (`84e91db`). Two
fresh Opus reviewers then read it against the outputs, the law and the registration: every
number held; they found a post hoc "weak spot" stated as a finding (arguably, some of the
misses are the registration's own general-clause limit instead), post hoc readings without their label in
the summary rows, missing limits (the flag rate's interval, the catch set's clustering, the
judge seeing only the cited clause) and a claim, in this paragraph, that the reviews had
happened before they had. All fixed in `6044846`; a third fresh Opus reviewer read that
fix alone (nothing high; medium: a post hoc reading still stated as fact in two places,
ho-id-15 not cleanly the general-clause limit, a terse-answer claim without its base rate),
fixed in the commit after it. After that, and after the final run, a low finding from an
audit was fixed in the script: the commit hashes it reads from `attempts.txt` and
`answers.json` go to git only if they are hashes (a test covers it). The recorded run, its
outputs and its verdict are unchanged; `summary` now rebuilds `summary.json` only at
`9e0ad5f`, the last commit before the change.

On 2026-12-17, overnight, the same check was run once on new answers (S24p). The code
(`29ab8b1`, `769213c`: `scripts/new_answers.py` and a `--study s24p` switch in the check's
script, with tests) and the registration's first part (`40e26d9`) were pushed before any
new answer existed; the answers were generated, committed and pushed unread (`05bfabe`); the
second part, with the counts and the prompt hash, was pushed (`981fbf2`) before the first
judge request; the run then pushed its start line, its answers, the watchdog line and its
summary in that order (`2f2eb46`, `233b5a5`, `8baeba9`, `86599e3`), and this README's
section was written afterwards. No reviewer had read the registration before it was pushed;
fresh reviews of the code, the registration and the write-up come after the run, and what
they change will be listed here. A fresh review of the write-up recounted every number from
the JSON files (all matched), re-read the 23 catch-set and 12 flagged answers against the law
(it agreed with the reading, though it counts gemma3:12b's ho-en-03 and ho-en-10 as judgement
calls rather than clear errors, which would make 5 to 8 of the 178 false alarms), and changed
only wording: the post hoc reading labelled non-blind where it was summarised, and the catch
set called what the code made it, answers citing no gold article. A follow-up review of
that fix found two places still saying all 12 repeat S24o's wrong clause and an older
"individual's" for Pasal 71 ayat (4), fixed them, and added the note on S24o's summary above.

Later the same night the check was run once more with gemma3:12b as the judge (S24q). The code
(`f8daff9`: `scripts/citation_support_s24q.py`, which adds the study without editing
`citation_support.py`, and its tests) was reviewed by one fresh Claude reviewer before the
registration was pushed; it recomputed every number in the draft and found no high-severity
problem, and its three medium findings (the summary's guard compared commits only, a subset
could come out "uninterpretable" alone, the 4,096-token context was assumed) and ten low ones
were fixed in `f10c987` and the registration (`87792b2`) before it was pushed. The run pushed
its start line, its answers, the watchdog line and its summary in that order (`1554d24`,
`21ea1ff`, `2ca85ce`, `16820a3`), and its README section was written afterwards. A fresh
review of that section found medium problems, fixed in `5c3add7` and `edebd46`: the
conclusion was broader than the registration's ("at this size", "the check itself"), the post
hoc reading wasn't labelled where it was summarised, it missed misreadings (Pasal 71 ayat (4),
Pasal 44 ayat (1), Pasal 23), and the start line's order rested on timestamps, not the code. A
second review checked those fixes against the law text and the run's files and changed only
wording.

S24r (the same night) developed a revised judge question on S24p's answers and tested it on
fresh ones. The new check is a separate module (`support_s24r.py`) and the study a separate
script (`scripts/citation_support_s24r.py`), so `support.py`, `citation_support.py`,
`citation_support_s24q.py` and `new_answers.py`, which guard S24o's to S24q's rebuilds, are
unchanged. Three prompt versions ran on the dev set (`3a57b16`, every verdict kept), with the
rule for picking one written down after the first; the registration's first part, with the
frozen version, was pushed (`b3115c7`) before any fresh answer existed; the answers were
generated and pushed unread (`ad6f7d6`); the second part, with the counts and both prompt
hashes, was pushed (`d29bb9c`) before the first test judge request; then each arm pushed its
start line, its answers, the watchdog line and its summary (`b43acd8`, `3415b80`, `0dbed76`;
`3d9025b`, `9458fb8`, `564f322`, `0adf9bc`, `cabb6b9`), and this README's section was written
afterwards. No reviewer read the registration before it was pushed. A review after the run
found medium problems in the write-up, fixed in `c642f22` (wording only): the wrong
expectation wasn't fully reported, two claims went further than the numbers (the dev gain's
cause, "traded false alarms for catches" on fresh answers), and What's next still read as if
the revised question were untried. A second review checked those fixes against the
registration, the run's files and the law text and changed only wording. CI could not confirm these commits: every run from 20:17Z on failed before the tests,
pulling `pgvector/pgvector` from Docker Hub (HTTP 429, rate limit), the reviewers' commits too;
locally 208 passed and 29 skipped (no Postgres).

S24s (the next morning) showed the judge more: the other clauses an answer cites and the
clauses a cited one refers to, with S24o's question unchanged. As with S24r, the new check is
a separate module (`support_s24s.py`) and the study a separate script
(`scripts/citation_support_s24s.py`, which reuses S24r's script for the paired table), so no
earlier study's guarded file changed. The rule for freezing a version was written down before
the only development run; the code and that run (`adc99e3`) and the registration's first part
(`4c7d5a2`) were pushed before any fresh answer existed, and generation waited until five
minutes after that push, with the PC clock's offset from GitHub's measured; the four
generators were pulled for the test and their answers pushed unread (`44e5233`); the second
part (`0615cba`) was pushed before the first test judge request; then each arm pushed its
start line, its answers and the watchdog line (`8e7828c`, `39f93cc`, `66195e7`; `f30def3`,
`6d90463`, `fe7ee61`) and the two summaries followed (`e157845`, `ee4d6bb`), and this README's
section was written afterwards. No reviewer read the registration before it was pushed. CI
was green again (the pgvector image now comes through `mirror.gcr.io`, pinned by digest).

S24t (2026-12-19) audited S24o to S24s as one diff (`63dd660..bc6c505`): every pre-registration
commit is an ancestor of its run's start line and was only appended to before the run; every
number in these five sections recomputed from `answers.json` by separate code, the paired
p-values with an exact binomial; every summary rebuilt byte for byte (S24o's at `9e0ad5f`);
a fresh clone passed the lint, type and non-Postgres tests. A fresh review found guards no test
could fail: `summary`'s refusals on an uncommitted or unpushed run or changed check code, S24s's
own code check, and the S24o and S24p summaries unpinned. Tests now cover each (shown by
mutation); no code, result or verdict changed.

S24u (2026-12-20) built the labelling the citation check's verdicts point to, and
pre-registered its analysis before the page was published: `scripts/flag_labels.py` draws the
sample and the planted controls by seed, writes the offline page and a key kept out of it,
`lock`s only a complete sheet, and `analyse`s only a sheet committed alone and pushed, with
the code unchanged since the registration. Two fresh Claude reviews before the push found one
high (the draft prereg named the planted clauses' topics, in a file the labeller is sent to)
and several medium problems (controls that shared a question with a sampled answer, a code
freeze that started only at the sheet, the intervals' handling of unsure answers, a page key
trap); all were fixed before registration, and the fixes were reviewed again.

## What's next, as the README had it until 2026-12-25

1. The failures above: unanswerable questions *inside* the law's topic, written and
   reviewed by a person before looking at answers. The other two parts are
   [measured](studies.md#two-fixes-for-the-wrong-point-citations-measured): the compare prompt didn't
   help. Neighbour context answered 49 of 60 against 44, but
   [on 40 new questions](studies.md#both-on-40-new-questions-measured), with the reranker on, it was 30 against 29 (3 against
   2, p = 1.0), so it is not worth its extra 120 words a question (unanswerable questions
   included) and is dropped.
2. Two prompts asked for full sentences. The first, `--sentences`, was
   [tested on its own](studies.md#a-prompt-that-asks-for-full-sentences-measured). It passed its
   pre-registered rule (full answers 48 to 56, p = 0.008; two of the gains were correct
   refusals turned into wrong answers), but it dropped bracketed citations (valid gold
   citation 44 to 39, not significant). The second, `--cited-sentences`, asks to keep the
   brackets. [On 40 new questions](studies.md#both-on-40-new-questions-measured) it mostly kept them,
   but it made no detectable difference (full answers 36 against 32, 4 against 0,
   p = 0.125), and two of its four gains were again lost refusals. What these questions point
   to instead is refusal itself. The default refused 5 of 40 with the gold clause in its
   context. Without the gold clause, `--cited-sentences` turned 2 of the default's 3 correct
   refusals into answers citing a clause that doesn't support them (id-03's is also wrong;
   id-11's conclusion is right), as `--sentences` did with 2 on the 60. So the next test is of
   refusal, not wording. Pasal 1 cited by its definition number (`[Pasal 10]` for
   definition 10) is now [read as Pasal 1](studies.md#pasal-1-cited-by-its-definition-number-read-as-pasal-1)
   by an opt-in check: 11 of the 1,760 saved answers, all 11 gains, none lost. The commoner
   `[Pasal 1 ayat N]` is [read as Pasal 1 too](studies.md#pasal-1-cited-with-its-definition-number-as-a-clause-read-as-pasal-1)
   by a second opt-in check: 34 answers, all gains, none lost, though 5 of them cite the
   wrong definition number (the gold is the whole article). A prompt that asks for
   `[Pasal 1]` on a definition was then [tested on the 60 and the 40](studies.md#a-prompt-that-asks-for-pasal-1-on-a-definition-measured):
   no detectable difference (2 against 0 on the 8 definition questions, p = 0.5; 2 against 3
   elsewhere), and it didn't fix the two answers it was written for (en-02 kept
   `[Pasal 1 ayat 7]`, ho-en-18 moved to `[Pasal 10]`; en-01's answer became the bare
   `[Pasal 1]`). That wording is not recommended. The opt-in readings already count most of
   these answers, so another wording, which would need a control sentence of similar
   length, is not a priority. The refusal test then
   [ran, with that control](studies.md#a-prompt-that-calibrates-refusal-against-a-control-sentence-measured):
   a sentence asking the model to refuse only when no excerpt addresses the question made no
   detectable difference against a neutral sentence of the same word count (both refused the
   same 3 of the 87 questions with the gold clause shown, against the default's 6; p = 1.0).
   The placebo stopped the same refusals (only one of them a real fix), and the calibrating
   sentence's only refusal difference of its own was to answer 2 questions without their
   gold clause, both wrongly. So no prompt sentence tested here fixes refusal. Of the 3
   refusals left, en-22 and ho-id-18 were shown only the gold clause that doesn't answer
   (retrieval), and ho-id-16 is a real false refusal on a negative question (do old rules lapse?) with its gold
   shown. The wrong answers without the gold clause point to in-topic unanswerable questions
   (item 1) and a check of what an answer says, not to another wording. That check
   [ran as registered](citation-check.md#a-check-of-what-an-answer-says-measured) on 2026-12-16: a judge
   reads each cited clause's text from the law and says whether it supports what the answer
   says where it cites it. Its verdict is "fit as a screen", on the threshold: it caught 11
   of the 15 known wrong-point citations (at least 11 needed) and flagged 15 of the 172
   answers the code checks call fully correct (limit 10%); by Claude's post hoc, non-blind
   reading, 10 of those 15 have real errors. Its rule recommended it as an opt-in screen that
   sends flagged answers to a person, not as a score; it isn't wired into the pipeline. It
   was then [tested on 312 answers nobody had read](citation-check.md#the-same-check-on-answers-nobody-had-read-measured)
   (S24p: three other generators, a catch set made by code from the gold annotations) and
   **did not replicate**: it caught 14 of 23 answers citing no gold article (17 needed), though
   it flagged only 12 of 178 fully correct answers. By Claude's post hoc, non-blind reading
   every one of the 23 cites a clause for the wrong point (one borderline), and 6 of the 9 misses restate a clause for a question it isn't about,
   so the next step was how the judge checks, not the catch set: for example, showing it the clauses a
   cited clause refers to, or asking first which question the clause answers, each tested
   on answers nobody has read, which item 1's in-topic unanswerable questions would still
   provide (both have since been tried: S24s and S24r, below). Until one passes, the check is not
   recommended as a screen. Changing the judge to gemma3:12b
   [didn't help](citation-check.md#the-same-check-with-another-judge-measured) (S24q, pre-registered, the
   answers already read): it caught 6 of the 23 ("misses"), none that qwen2.5:14b-8k had
   missed, and flagged 2 of 178; by Claude's post hoc, non-blind reading it passes clauses
   that say the right thing about the wrong question. As registered, the next suspect was the
   check itself (what the judge is shown and the question it is asked) rather than which
   model judges, though one other judge on 23 answers can't rule that out. A
   [revised question](citation-check.md#a-revised-question-for-the-check-tested-on-fresh-answers) (S24r: is
   the clause about what the question asks, then does it support the statement), developed on
   S24p's answers and tested, pre-registered, on 297 fresh ones, caught 17 of 22 but flagged
   13 of 113 fully correct answers ("catches, but flags too many"); S24o's question on the
   same answers was "partial" (16 caught, 12 flagged), and the two differ by one or two
   answers either way, no measurable difference. By Claude's post hoc, non-blind reading,
   on its misses the judge named the two points but misdescribed the clause or ignored a
   mismatch it had named. So this rewording didn't close the gap (22 answers can't show a small gain, so it
   isn't shown to be no better either). The other lever, what the judge is shown, was then
   [tried the same way](citation-check.md#more-shown-to-the-judge-tested-on-fresh-answers) (S24s, pre-registered,
   426 fresh answers from four other generators): with the answer's other cited clauses and the
   clauses a cited one refers to in front of it, the judge caught 41 of 45 but flagged 32 of 190
   fully correct answers ("catches, but flags too many"), and S24o's check on the same answers
   did the same (41, 27); the two can't be told apart. By Claude's post hoc, non-blind reading
   about half of each check's flags are real errors the code checks pass, and the judge still
   faulted clauses for parts that other, shown clauses cover. So neither the question nor what
   the judge is shown has closed the flag side with this judge, and the bar's flag half itself
   counts real errors as costs. The next steps need a person: labelling the flags (which are
   errors) would turn the flag half into a measured false-alarm rate, and item 1's in-topic
   unanswerable questions would add a tier this catch set lacks (no answer here cited a clause
   for an unanswerable question); a larger judge than this PC
   can hold is the other untried change. The first of those is now built and
   [pre-registered](prereg-s24u-flag-labels.md) (S24u): an offline page shows the owner,
   a native Indonesian speaker, a seeded, stratified, blinded sample of 60 of S24s's judged
   answers (104 cited clauses, plus 6 answers with a citation swapped by code to an unrelated
   clause as controls) with each cited clause's text from the law, and asks of each citation
   whether the clause supports what the answer says where it cites it; the registered
   analysis then measures both checks' recall and false-alarm rate against those labels,
   weighted back to the 295 judged answers, with S24o's bars. **Registered, waiting for the
   owner**; nothing has been labelled. A
   hybrid that weighs BM25 by the
   question's language has a
   first reading: its simplest form, dense for English questions and hybrid for Indonesian
   ones (using each question's labelled language; a deployed version would need a language
   detector), can be read from the saved matrix without a new run
   ([`scripts/routed_hybrid.py`](../scripts/routed_hybrid.py) →
   [`docs/results/routed-hybrid.json`](results/routed-hybrid.json); computed on
   2026-12-11 after the matrix was seen, so a post-hoc reading, retrieval only). On hit@3 it
   beats the plain hybrid on clauses (0.78 against 0.65; 9 questions against 1, exact McNemar
   p = 0.021) and on 256-word windows (0.85 against 0.73; 8 against 1, p = 0.039), but that
   only restates the English result above (BM25 hurts English questions), since the two
   differ only on those. It never beats dense alone significantly: 0.78 against 0.83 on
   clauses (1 against 4), 0.85 against 0.87 on 256-word windows, and 0.85 against 0.80 on
   512-word windows (5 against 2, p = 0.45), where BM25 may help the Indonesian questions
   without the reranker.
   With the reranker the routed and dense versions are identical on every chunking (the
   plain hybrid is 3 questions behind on clauses, level elsewhere). Five of the twelve
   comparisons have no discordant question, so seven were really tested, and neither
   p under 0.05 survives a correction for seven. So a language weight was worth an
   answer-level test only with a BM25 weight below 1, chosen on new questions. That is now
   [measured](studies.md#a-bm25-weight-chosen-on-the-60-and-tested-on-the-40) on clause chunks: the 60
   chose weight 0, which is dense, with and without the reranker and for each language
   alone, and the 40 would have chosen the same. So there is no answer-level test of a BM25
   weight on clauses. Weights far below 0.25, and 512-word windows, were then
   [chosen on the 60 and tested on the 40 the same way](studies.md#bm25-weights-below-025-and-on-512-word-windows):
   without the reranker the 60 chose 0.1 on clauses and 0.75 on windows, and each tied dense
   on the 40 (33 and 33, 36 and 36; 2 questions against 2, p = 1.0); the Indonesian weights
   (0.02, 0.5) found the same Indonesian questions as dense; with the reranker the 60 chose 0.
   So no BM25 weight earned an answer-level test. That isn't proof that none helps: dense
   misses only 3 to 7 of the 40, fewer than the 9 a pass needed at the registered level, so
   a gain the size the 60 suggested couldn't have shown, and the 40 are now spent for BM25
   choices. Settling it
   would need new questions that dense finds harder. For 512-word windows it also matters
   little for the default: all six 512-word setups in the matrix answered significantly
   worse than the default, even those that retrieve as well.
3. A lawyer's and a native speaker's read of the golden set.

## In brief, as the README had it until 2026-12-25

The six planned sessions are done (the text and the index; retrieval and the golden set;
cited answers; the experiment matrix; the API, the UI and the gate; this write-up), and all
18 answer cells of the matrix have run. Later sessions added the tests further down. The
pieces: the law as clean, structured text, a pgvector index, three retrievers and a
reranker, a 60-question golden set, answers that cite their articles, scored by
[llm-evalkit](https://github.com/Julminus/llm-evalkit) and by deterministic citation checks,
the experiment matrix below that compares the setups, and an API and a chat page that trace
every request, with an evaluation gate in CI. The main results are in the table above;
besides those:

- No BM25 weight in the hybrid was shown to beat dense retrieval alone. On clause chunks,
  with weights 0, 0.25, 0.5, 0.75 and 1 chosen on the 60 by a rule committed first, the
  best weight was 0, dense itself ([details](studies.md#a-bm25-weight-chosen-on-the-60-and-tested-on-the-40)).
  Smaller weights on clauses (the 60 chose 0.1), and 512-word windows (0.75), were then
  chosen the same way: on the 40, each found a gold article in the top 3 for exactly as
  many questions as dense, though dense left too few misses for a gain to reach the
  registered level ([details](studies.md#bm25-weights-below-025-and-on-512-word-windows)).
- All 18 pre-registered tests (S24u waiting for its labels) on one page, nulls included, with the commits that show which rules provably came first: [`docs/preregistrations.md`](preregistrations.md).
- Every push re-scores a regression subset in CI from recorded model calls; the
  [diagram](../README.md#how-it-works) shows the pieces.
