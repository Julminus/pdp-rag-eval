# The citation check, in full

**Ahmad: don't open this page until the S24u label sheet is downloaded.** It holds the README's
former text on the citation check, which the labelling page's "Keep it blind" list covers.

The write-ups of the five pre-registered tests of a judge that reads each cited clause against
what the answer says. They were
moved here from the README on 2026-12-25, word for word apart from link targets, so "this
README", "above", "below" and "What's next" mean the README as it was then (What's next is now in
the [build log](build-log.md#whats-next-as-the-readme-had-it-until-2026-12-25)).

- [The citation check, test by test](#the-citation-check-test-by-test)
- [A check of what an answer says, measured](#a-check-of-what-an-answer-says-measured)
- [The same check on answers nobody had read, measured](#the-same-check-on-answers-nobody-had-read-measured)
- [The same check with another judge, measured](#the-same-check-with-another-judge-measured)
- [A revised question for the check, tested on fresh answers](#a-revised-question-for-the-check-tested-on-fresh-answers)
- [More shown to the judge, tested on fresh answers](#more-shown-to-the-judge-tested-on-fresh-answers)
- [The README's limits entry](#the-readmes-limits-entry)

## The citation check, test by test

| Test | Result | Source |
|---|---|---|
| A judge checking each cited clause, from the law's text, against what the answer says (pre-registered, in sample) | "fit as a screen", on the threshold: caught **11 of 15** known wrong-point citations (at least 11 needed), flagged **15 of 172** answers the code checks call fully correct (limit 10%); by Claude's post hoc, non-blind reading, 10 of those 15 have real errors (7 wrong or incomplete answers, 3 right answers citing the wrong clause) | [Details](#a-check-of-what-an-answer-says-measured) |
| The same check on 312 new answers nobody had read (three other generators), catch set made by code (pre-registered) | **did not replicate**: "partial", caught **14 of 23** answers citing no gold article (at least 17 needed), flagged **12 of 178** fully correct answers (6.7%, limit 10%); no longer recommended as a screen. By Claude's post hoc, non-blind reading all 23 cite a clause for the wrong point (one borderline), and 6 of the 12 flags are real errors | [Details](#the-same-check-on-answers-nobody-had-read-measured) |
| The same check with another judge, gemma3:12b, on the same 312 answers (pre-registered; the answers already read) | "misses": caught **6 of 23** (at least 17 needed; qwen2.5:14b-8k caught 14), flagged **2 of 178**; it caught none of the answers qwen missed, so changing the judge to gemma3:12b doesn't close the gap (one other judge, 23 answers) | [Details](#the-same-check-with-another-judge-measured) |
| A revised question for the judge (is the clause about the question asked?), developed on those 312 answers and tested on 297 fresh answers from three other generators (pre-registered) | "catches, but flags too many correct answers": caught **17 of 22** (17 needed) but flagged **13 of 113** fully correct answers (at most 11); the first test's question on the same answers: 16 of 22, 12 of 113 ("partial"); no measurable difference between the two; neither recommended as a screen | [Details](#a-revised-question-for-the-check-tested-on-fresh-answers) |
| More shown to the judge (the other clauses the answer cites, and the clauses a cited one refers to), the first test's question unchanged, tested on 426 fresh answers from four other generators (pre-registered) | "catches, but flags too many correct answers": caught **41 of 45** (34 needed) but flagged **32 of 190** fully correct answers (at most 19); the first test's check on the same answers: 41 of 45, 27 of 190, the same verdict; the two can't be told apart (catches 1 against 1, flags 8 against 3, p = 0.23); no check recommended as a screen | [Details](#more-shown-to-the-judge-tested-on-fresh-answers) |

## A check of what an answer says, measured

The citation checks in code read labels only: a citation is valid if the clause exists,
grounded if it was in the context, gold if its article is a gold article. A real clause cited
for the wrong point passes all three (the five worst answers above), and so do several wrong
answers from the prompts tested since. This check asks a judge instead, one request per
citation: the question, the whole answer, the bracket(s) that carry the citation, and the
cited clause's text **from the law** (not the context), each in its own tag. The judge,
qwen2.5:14b-8k at temperature 0, says whether that clause supports what the answer says
there, as an answer to that question: `supported`, `not_supported` or `unclear`. A citation
of a clause the law doesn't have is `not_supported` without a request. The code is
[`src/pdp_rag_eval/support.py`](../src/pdp_rag_eval/support.py), run by
[`scripts/citation_support.py`](../scripts/citation_support.py). It reads saved answers only; no
answer was generated.

**The rule, pushed before any model ran**
([`docs/prereg-s24o-citation-support.md`](prereg-s24o-citation-support.md), commit
`030a224`, its CI run created 2026-12-15 20:45:38Z; two pre-run corrections appended in
`f5f8011` and `1f4220e`, the last on GitHub by 21:00:50Z; the run's start line was pushed in
`e3314cb` before its first judge request, at 00:27:10Z by the PC's clock on 2026-12-16):

- **The answers:** 262 distinct answers from 7 saved results files (S21, S22, S24d, S24f
  twice, S24l twice); 30 refusals and 14 answers without a bracketed citation need no
  request, and 9 citations name a clause the law doesn't have, so 252 judge requests.
- **Primary 1, catches:** of 15 known wrong answers (the README's real clauses cited for the
  wrong point; 6 where the statement says something the clause doesn't, *sentence* tier, and
  9 where it restates a clause about another point, *question* tier), how many have a
  registered wrong citation judged `not_supported`.
- **Primary 2, flags:** of the 172 answers the code checks call fully correct (and that are
  not among the 24 known wrong answers), the share flagged `not_supported`. It is an upper
  bound on false alarms: a flagged answer may be really wrong.
- **The verdict:** "uninterpretable" if more than 5% of requests end in `error` or a prompt
  could pass the 8,192-token context; "fit as a screen" at 11 or more caught and at most 10%
  flagged; "catches, but flags too many correct answers" at 11 or more and above 10%;
  "misses" at 7 or fewer; otherwise "partial".
- **Known before the run:** every catch-set answer had been read against the law before the
  judge prompt was written, so the catch count is a development-set number, likely
  optimistic; 15 answers can't estimate a rate closely. Whatever the verdict, the default
  pipeline doesn't change.

From [`docs/results/citation-support/`](results/citation-support/)
([`summary.json`](results/citation-support/summary.json); every verdict, reason and raw
reply in [`answers.json`](results/citation-support/answers.json)):

| Measure | Result |
|---|---|
| **Primary 1:** catch-set answers caught | **11 of 15** (*sentence* 5 of 6, *question* 6 of 9) |
| **Primary 2:** fully correct answers flagged `not_supported` | **15 of 172 (0.087)**, on 10 of their 75 questions |
| Judge requests, errors, re-asks | 252, 0, 0 |
| Largest prompt of one request | 1,506 tokens (+ 512 reply tokens, under 8,192) |
| Reported: caught, `unclear` counted as a catch | 12 of 15 |
| Reported: the 9 other known wrong answers caught | 5 of 9 |
| Reported: fully correct answers with any citation `not_supported` or `unclear` | 27 of 172 |
| Reported: S21's and S22's id-11 (valid citations, no gold article) | both `supported` |
| Flags on all 262 answers | 159 supported, 45 not supported, 14 unclear, 30 refused, 14 no citation |
| Citation verdicts (with the 9 decided by the check) | Indonesian 82 supported, 20 not supported, 5 unclear; English 110, 34, 10 |

**The registered verdict is "fit as a screen":** 11 of 15 caught, at least 11 needed, and
15 of 172 fully correct answers flagged (8.7%, at most 10% allowed), with no errors. As the
rule says, the check is recommended as an opt-in screen that sends flagged answers to a
person, not as a score. Today it runs over saved answers through the script; it isn't wired
into `pdp-rag generate`, the API or the gate, and nothing in the default pipeline changes.
The next step the rule names is a test on answers nobody has read: What's next item 1's
in-topic unanswerable questions, once a person has written them.

**It did not replicate.** That test then ran on 312 new answers from three other
generators, with a catch set made by code instead of by reading: the same check caught 14 of
23 (17 needed) and flagged 12 of 178 fully correct answers, so "partial"
([S24p, below](#the-same-check-on-answers-nobody-had-read-measured)). As its registration
says, the check is **no longer recommended as a screen** without a new test; the
recommendation above is what S24o's own rule said, before this test.

How much the verdict carries:

- **It passed on the threshold.** 11 is the lowest count that passes; one catch fewer would
  have been "partial". 11 of 15 has an exact 95% interval of 0.45 to 0.92, and the 15 were
  read before the prompt was written. They aren't independent either: en-09 and id-25 are
  each in the catch set twice, from two runs, and all four were caught, so the 11 catches
  fall on 9 questions. So the run shows the check can see most of these cases, not that it
  finds a given share of new ones.
- **A pass doesn't show the flag rate is under 10%**, as the registration said: 15 of 172
  has an exact 95% interval of 0.050 to 0.140, read as independent, and the 15 fall on 10
  questions (id-23 alone has 4, the same answer, near word for word, from four runs), so the
  real uncertainty is wider. 12 more fully correct answers were flagged `unclear`, which the
  rule doesn't count (27 of 172 with them); none was flagged `error`, so counting `error`
  as flagged also gives 15.
- **The four misses**, with the judge's reasons in `answers.json`: S21's id-17 (Pasal 22
  ayat (4), how a consent request must be worded, restated for "what must they tell me";
  judged supported), S21's en-29 (registered *sentence* tier: the answer gives Pasal 33's
  grounds for refusing to *change* data as grounds for refusing to *restrict* processing,
  and says "may" where the law says "must"; supported), S24f's ho-id-15 (Pasal 71 ayat (4)'s
  substitute prison term, which Pasal 72 ayat (1) replaces for a corporation; supported) and
  S24l's id-03 (`[Terikat] [Pasal 2 ayat 1]`, where the exemption is in ayat (2); unclear,
  the miss the registration predicted). Post hoc, from these four, and only a hypothesis:
  id-03 is the limit the registration named, a general clause that an exception elsewhere
  overrides, which a judge shown only the cited clause can't see; ho-id-15 is partly that
  (Pasal 72 ayat (1) holds the corporate rule) but also a party mismatch the prompt tells the
  judge to mark `not_supported`, since the question names a corporation; en-29 is a mismatch between the statement and its clause that the judge accepted; only id-17 is
  a clause restated correctly for a question it doesn't answer. The tiers don't separate
  either (5 of 6 against 6 of 9). The other known wrong answers that repeat id-17's or
  en-29's wrong citation (three, the same questions, so not independent) were also judged
  supported; the fourth miss there is S24l's ho-id-19, a wrong definition number the check
  can't see by design. S21's and S22's id-11, which the prompt's rule makes `not_supported`,
  were both judged supported.

**Post hoc: the 15 flagged fully correct answers, read against the law** (by Claude, after
the run and knowing the judge's verdicts, so not blind; no person has checked it; not part
of the rule). By this reading ten have a real error that every code check passes, on 5
questions: seven give the reader a wrong or incomplete answer (id-23, en-24, ho-id-01), and
three reach the right conclusion but attribute it to the wrong clause (ho-en-10, ho-en-03):

- id-23, 4 answers: "the company must *delete* the data within 3 × 24 hours"
  `[Pasal 43 ayat 1]`. Pasal 43 ayat (1) requires deletion on withdrawal but sets no time;
  the 3 × 24 hours is Pasal 40 ayat (2)'s limit for *stopping processing*, which the
  answers don't mention.
- en-24, 2 answers (S21, S24d): S21's says the data "can still be sent abroad" and cites
  Pasal 56 ayat (3), which requires the binding safeguards the question says are missing;
  S24d's says it "cannot" be sent, citing the same clause. The law's answer is ayat (4):
  only with the person's consent. Neither answer is supported by ayat (3).
- ho-id-01: lists Pasal 3's principles and adds "kerahasiaan (confidentiality) is not
  mentioned". Pasal 3 huruf h is kerahasiaan: the answer contradicts its own clause.
- ho-en-10, 2 answers, and ho-en-03: the conclusion is right, but the clause cited for it
  doesn't say it, which the code checks pass because the clause's article is gold. That the
  controller stays responsible is Pasal 51 ayat (3); both answers attribute it to ayat (1)
  (itself a gold clause for ho-en-10, but about the processor following instructions; S24f's
  answer even restates it with the roles swapped, "the company must follow its
  instructions"). S24f's answer also cites ayat (6) for what the processor answers for, correctly, and the judge
  marked that citation `not_supported` too: a false alarm inside a flagged answer. That
  recorded and written consent have the same legal force is Pasal 22 ayat (3); ho-en-03
  cites ayat (2).

Four are false alarms: id-08 (the judge faulted an uncited part, the right to ask), S24d's
en-18 (faulted for leaving out the other grounds in Pasal 42 ayat (1), completeness that
the prompt says not to judge), ho-id-18 (Pasal 17 ayat (2) does lift ayat (1)'s ban on
identifying people, for law enforcement) and ho-id-05 (faulted for "company" where the clause
says "controller"). One is borderline: ho-en-08 (being told is supported by Pasal 48 ayat (2);
"the data will be transferred according to the law" simplifies ayat (3), which it doesn't
cite). So, by this reading, 4 or 5 of the 172 are false alarms (about 2 to 3%), and the
screen found real errors on 5 questions that the code checks call fully correct. Only the
15 flagged answers were read: the 12 flagged `unclear` and the 145 judged supported were
not, so this says nothing about errors the judge passed, and the "172 fully correct"
already holds at least 10 that aren't.

What it doesn't show: one judge, one prompt and one server build (Ollama 0.40.18, judge
digest `af304f5c…`, both in `answers.json`); temperature 0 and a throwaway "Hi" before each
request make it repeatable there, not across builds. qwen2.5:14b is the generator's larger
sibling and may share its readings. No person labelled any answer: the catch set, the tiers
and the reading above are Claude's. The check works at clause level, so a wrong definition
number or point letter inside a cited clause can't be seen, and an answer that misses the
question with clauses that do support what it says (id-11), or adds an uncited wrong claim,
is not its job. The judge sees only the cited clause, not the clauses it refers to: Pasal 17
ayat (2) says only that "ayat (1) huruf b and c" are exempted, so the judge never saw that
huruf c is the ban on identifying people (the ho-id-18 false alarm), and its reasons on
Pasal 56 ayat (3) say the conditions of ayat (2) are "not specified".

**Against the expectation written before the run:** 5 or 6 of the 6 *sentence* cases (5),
3 to 6 of the 9 *question* cases (6), 8 to 12 caught (11), "likely partial, possibly fit as
a screen" (fit, on the threshold). The flag rate was expected at 5 to 15% (8.7%), mostly on
terse answers and on Pasal 1 definitions cited as the whole article. Whether flags favour
terse answers wasn't measured: 10 of the 15 are one sentence, but so are most of the 172.
None of the 15 is on Pasal 1.

**How it ran** (excerpts of the local logs in
[`run-log.txt`](results/citation-support/run-log.txt)). One attempt, final: started
00:27:10Z, finished 00:30:59Z (3 min 49 s for 252 requests), on a private Ollama server
(port 11435, `LLAMA_ARG_CACHE_RAM=0`, `OLLAMA_MAX_LOADED_MODELS=1`; its log says "prompt
cache is disabled") with one model load, the judge's, and nothing else loaded; the main
server on 11434 had no model loaded either (its `/api/ps` was empty before the run). The
script's memory gate (at most 28.0 GB committed) passed; it doesn't record its reading, and
the watchdog's last logged peak before it was 24.39 GB. Committed memory peaked at 34.9 of 40.1 GB with the judge loaded; RAM in use stayed under 22.3 GB.
The commit watchdog the registration names logged only those peaks, and the server log has
no restart, so the line written before `answers.json` was opened is `watchdog: none`
([`attempts.txt`](results/citation-support/attempts.txt)). Departures from the
registration's text, none in the rule or the inputs: the server was also given
`OLLAMA_MODELS` (where this PC keeps its models); `qwen2.5:14b-8k` was the copy already
created from the Modelfile, not re-created (its digest is recorded); and a second, RAM
watchdog was also running, which the registration doesn't name. Its log was read too, and it
logged nothing during the run.

`uv run python scripts/citation_support.py summary` rebuilds `summary.json` from
`answers.json` without a model, byte for byte, at `9e0ad5f` (`git checkout 9e0ad5f`, run it,
then `git checkout main`). On later commits it refuses by design, because the script changed
after the run: it now checks that the commit hashes it reads from `attempts.txt` and
`answers.json` are hashes (7 to 40 lowercase hex characters) before giving them to git, so a
value like `--output=<file>`, planted by someone with push access, can't reach `git diff` as
an option (a test covers it). That change touches no prompt, reading or rule; the recorded
run, its outputs and its verdict are unchanged. `run` now refuses on this repository by
design: a finished run that isn't void is final. S24p's code (`29ab8b1`) then added two keys
to the summary for every study ("catch set, distinct questions caught" and "by file (first
seen)"), so from that commit on the script's summary of S24o's answers is no longer S24o's
`summary.json` byte for byte; without those two keys it is, and the primary numbers and the
verdict are the same (11 of 15, 15 of 172, "fit as a screen"). `9e0ad5f` is still the
commit whose `summary` rebuilds the committed file.

## The same check on answers nobody had read, measured

S24o's "fit as a screen" came from a catch set Claude had picked and read before writing the
judge prompt, so it was in sample. This test (S24p) ran **the same check, unchanged**
(`support.py` as registered in `030a224`, the same judge, digest, server build and settings)
on **312 new answers nobody had read**, with a catch set **made by code** from the gold
annotations instead of by reading.

**The rule, pushed before the answers existed**
([`docs/prereg-s24p-new-answers.md`](prereg-s24p-new-answers.md), part 1 in `40e26d9`,
its CI run created 2026-12-16 19:05:23Z; part 2, with the counts and the prompt hash, in
`981fbf2`, 19:12:02Z, before any judge request: `run` refuses unless HEAD is on
`origin/main`, and its start line names `981fbf2`):

- **The answers:** three generators this repository had never used for answers, llama3.1:8b,
  gemma3:12b and sailor2:8b (built on Qwen2.5, the judge's family), each answering all 110
  questions (the 60, the 40 and the 10 unanswerable) with the default prompt at temperature
  0, on the contexts the default setup (clause chunks, dense, no reranker) had retrieved and
  recorded for S22 and S24l ([`scripts/new_answers.py`](../scripts/new_answers.py) rebuilds
  them from the law by label, not through `pdp-rag generate`, which retrieves from Postgres,
  not started that night; the registration says so; all 110 prompts were answered from S24l's reply cache, so they
  are that run's prompts byte for byte). No database or embedder ran, so only the generator
  changed. The answers were committed and pushed unread (`05bfabe`) before Part 2; only
  counts were printed.
- **Catch set, by code** (`citation_support.by_code`): an answer to an answerable question
  that is not a refusal, cites at least one clause the law has, and cites **no gold
  article**; or any such citation on an unanswerable question. Its wrong citations are every
  real clause it cites. **Correct set:** S24o's "fully correct" (every citation valid and
  grounded, every cited article gold).
- **Verdict:** S24o's thresholds as shares: "fit as a screen" if at least 11/15 of the catch
  set is caught and at most 10% of the fully correct answers flagged, "misses" at 7/15 or
  fewer, otherwise "partial"; "too few to tell" under 10 catch-set or 40 fully correct
  answers. On "fit" S24o's verdict replicates; on anything else but "too few" or
  "uninterpretable", it doesn't, and the check is no longer recommended as a screen without
  a new test.
- **Known before:** on S24o's own answers this code-made set would have held 22 answers, 15
  caught (0.68, "partial"), so the expectation written down was "partial more likely than
  fit".

From [`docs/results/citation-support-s24p/`](results/citation-support-s24p/)
([`summary.json`](results/citation-support-s24p/summary.json); every verdict, reason
and raw reply in [`answers.json`](results/citation-support-s24p/answers.json); the
answers in [`new-answers/`](results/new-answers/)):

| Measure | Result |
|---|---|
| Answers (distinct), refusals, without a bracket | 312, 43, 52 |
| **Primary 1:** catch-set answers caught | **14 of 23 (0.61**, exact 95% 0.39 to 0.80; at least 17 needed), on 11 of their 15 questions |
| **Primary 2:** fully correct answers flagged `not_supported` | **12 of 178 (0.067**, 0.035 to 0.115; at most 17 allowed), on 10 of their 82 questions |
| Judge requests, errors, re-asks, largest prompt | 259, 0, 0, 1,280 tokens (+ 512, under 8,192) |
| By generator: caught; fully correct flagged | llama3.1:8b 4 of 7, 5 of 64; gemma3:12b 5 of 10, 5 of 78; sailor2:8b 5 of 6, 2 of 36 |
| Reported: caught with `unclear` counted; fully correct with any `not_supported` or `unclear` | 15 of 23; 18 of 178 |
| Reported: fully correct answers whose every citation is a gold clause, flagged | 8 of 166 |
| Catch set by tier | all 23 no-gold (no answer to an unanswerable question cites a real clause) |
| Flags on all 312 answers | 169 supported, 41 not supported, 7 unclear, 43 refused, 52 no citation |

**The registered verdict is "partial": S24o's "fit as a screen" did not replicate on new
answers.** The flag half held (6.7%, under the 10% limit), the catch half didn't: 14 of 23
caught, where 17 were needed. As registered, the check is no longer recommended as a screen
without a new test; nothing in the default pipeline changes (it was never wired in). This
doesn't show the check is worse on new answers than on S24o's: 14 of 23 (0.39 to 0.80)
and S24o's 11 of 15 (0.45 to 0.92) overlap widely, and the 23 fall on 15 questions. It
shows the in-sample pass doesn't carry over at the registered bar.

**Post hoc: all 23 catch-set answers and the 12 flagged answers, read against the law** (by
Claude, after the run and knowing the verdicts, so not blind; no person has checked it; not
part of the rule). The concern registered in advance, that the code-made set might hold
answers whose off-gold citation is right, doesn't explain the misses: by this reading **every
one of the 23 cites a real clause for the wrong point** (one borderline: gemma3:12b's en-19
gives Pasal 43 ayat (1)'s grounds for *deleting* data as grounds for *destroying* it, which is
Pasal 44 ayat (1)). So the catch rate on answers really wrong by this reading is also 14 of
23. The 9 misses:

- **Six restate their clause, or nearly, for a question it isn't about** (S24o's *question*
  tier): id-17 twice (llama3.1:8b, gemma3:12b; Pasal 22 ayat (4), how a consent request with
  other purposes must be worded, for "what must they tell me", which is Pasal 21; the same
  miss as S24o), llama3.1:8b's en-07 (Pasal 55 ayat (1), controller-to-controller transfer,
  for portability, which is Pasal 13), gemma3:12b's en-14 (Pasal 74's two-year adjustment for
  "when does the law come into force", which is Pasal 76; `unclear`), gemma3:12b's ho-en-12
  ("Yes" to sanctions for skipping an impact assessment, citing the duty, Pasal 34 ayat (1),
  not the sanction, Pasal 57 ayat (1)) and sailor2:8b's ho-id-15 (Pasal 71 ayat (4), the
  general substitute prison term, quoted for a corporation, which is Pasal 72 ayat (1);
  S24o's miss again).
- **Three say something their clause doesn't** (*sentence* tier): llama3.1:8b's id-12
  (Pasal 33's grounds for refusing to *change* data, and a ground for *destroying* it, given
  as limits on deletion and withdrawal, which are Pasal 15 ayat (1); gemma3:12b's answer with
  the same Pasal 33 was caught), gemma3:12b's en-09 ("No" to legitimate interests, citing
  Pasal 23 on void contract clauses; Pasal 20 ayat (2) huruf f allows them) and the en-19
  borderline above.

12 of the 23 are on the 7 questions where S24o's catch set already had a wrong citation
(id-12, id-17, id-25, en-07, en-09, ho-id-11, ho-id-15), and 11 of them cite the clause S24o's
set had marked wrong (gemma3:12b's ho-id-11 cites only Pasal 35, which S24o's answer cited
next to it): other generators, the same retrieved context, the
same mistake. Of those 12, 6 were caught; of the other 11, 8. Too few to read anything into,
and post hoc.

**The 12 flagged fully correct answers:** by this reading **6 have real errors** that every
code check passes: four wrong answers (llama3.1:8b's id-23, "delete within 3 × 24 hours",
S24o's error again, the time limit being Pasal 40 ayat (2)'s for stopping processing;
llama3.1:8b's ho-en-10, "No, the processor takes responsibility", where Pasal 51 ayat (3)
keeps it with the controller and ayat (6), the one cited, is about processing outside
instructions; gemma3:12b's id-03, "yes, you are bound" for keeping friends' numbers, which
Pasal 2 ayat (2) exempts; sailor2:8b's ho-id-16, "yes, old rules lapse", citing Pasal 75,
which says they stay in force) and two right conclusions on the wrong clause (gemma3:12b's
ho-en-03 cites ayat (1) where Pasal 22 ayat (3) gives recorded consent the same force;
gemma3:12b's ho-en-10 cites Pasal 51 ayat (1) for what ayat (3) says). **5 are false
alarms**: id-18 twice (llama3.1:8b, sailor2:8b: Pasal 22 ayat (5) voids consent that fails
ayat (4)'s clarity rules, which the judge, seeing only ayat (5), couldn't see), llama3.1:8b's
en-21 (ayat (1) faulted for the "before and after" that ayat (2), cited in the same bracket,
supplies), gemma3:12b's id-24 (the judge read the officer's tasks as cited to Pasal 53 ayat
(1); they are cited to Pasal 54 ayat (1)) and gemma3:12b's en-06 (the judge tied `[Pasal 41
ayat 2]`, cited for "there are exceptions", to the 3 × 24 hours sentence before it). **1 is
borderline**: llama3.1:8b's ho-id-04, a bare `[Pasal 29 ayat 1]` (ensure accuracy) for "must
the controller check the data", which ayat (2) (verify) answers. So 5 or 6 of the 178 are
false alarms (about 3%), close to S24o's 4 or 5 of 172.

**What it shows, and what it doesn't.** The flag rate replicated, and the false alarms are
the same kinds as S24o's (the judge sees only the cited clause, not the clause it refers to;
in a long answer it ties a bracket to the wrong statement). The catch rate did not reach the
bar, and by the post hoc reading the shortfall is the judge's, not the code-made set's: 6
of the 9 misses are a clause restated for a question it doesn't answer, the kind S24o's
registration expected the judge to pass. The answers are new, but the questions, gold
annotations and contexts are S24o's, 12 of the 23 catch-set answers are on S24o's 7
questions with a wrong citation (11 of them citing the same clause), and each generator brings its own style (44 of the 52 answers without a bracket
are sailor2:8b's), so "out of sample" and "another generator" are mixed. sailor2:8b is
built on the judge's model family (Qwen2.5); with 6 catch-set and 36 fully correct answers, whether that mattered
can't be told. One judge, one prompt and one server build, as in
S24o; no person labelled anything.

**How it ran** (excerpts of the local logs in
[`run-log.txt`](results/citation-support-s24p/run-log.txt)). Generation 02:04 to 02:08
local time (UTC+7) on a private Ollama 0.40.18 server (port 11435, `LLAMA_ARG_CACHE_RAM=0`,
`OLLAMA_MAX_LOADED_MODELS=1`), one model loaded at a time with a 4,096-token context (the
largest prompt and reply 2,117 tokens). The judge's run: one attempt, final, started
19:11:53Z, finished 19:15:49Z (3 min 56 s for 259 requests), one model load, the judge's;
the watchdog line (`watchdog: none`) was pushed before `answers.json` was opened. Committed
memory: 17.6 GB before the judge's run, about 28.9 GB with the judge loaded, 30.3 of 39.1 GB
at the night's peak (gemma3:12b loaded); RAM in use under 15.6 GB all night. Departures from
the registration's text: none in the rule or the inputs; the RAM watchdog, which S24p's
registration doesn't name, also ran and logged nothing in the window.
`uv run python scripts/citation_support.py summary --study s24p` rebuilds `summary.json`
from `answers.json` without a model.

## The same check with another judge, measured

S24p's shortfall looked like the judge's: by Claude's post hoc, non-blind reading all 23
catch-set answers were real wrong-point citations, and in llm-evalkit (S6t, S6u) gemma3:12b
had caught far more invented facts than qwen2.5:14b. This test (S24q) changed **only the
judge**: gemma3:12b in place of qwen2.5:14b-8k, on S24p's 312 answers, with S24p's prompts
(hash `f6ccc5b9…`), `support.py` as registered in `030a224`, the same code-made catch set
(23) and fully correct set (178), and S24p's rule.

**The rule, pushed before gemma3:12b judged anything**
([`docs/prereg-s24q-gemma-judge.md`](prereg-s24q-gemma-judge.md), `87792b2`, its CI run
created 2026-12-16 19:54:40Z; the code in `f8daff9` and `f10c987`, after one fresh review):

- **Not blind.** The answers, qwen2.5:14b-8k's verdicts and the post hoc reading were public
  and read; only gemma3:12b's verdicts were unseen. The judge was chosen *because* S24p
  failed, so the registration said a pass would call for a test on answers neither judge had
  seen, not count as a replication.
- **What changed with the judge:** its digest (`b92b2185…`, registered from the model store
  and matched by the server), a 4,096-token context bound (gemma3:12b's default on this PC; the
  server's log showed `n_ctx = 4096`), and a 20 GB memory gate. A separate script,
  [`scripts/citation_support_s24q.py`](../scripts/citation_support_s24q.py), adds the study to
  `citation_support.py` without editing it, so S24p's `summary` still rebuilds byte for byte.
- **Verdict:** S24p's: "fit as a screen" at 17 or more of 23 caught and at most 17 of 178
  flagged; "misses" at 10 or fewer caught; otherwise "partial".
- **Secondary:** the same rule without the answers gemma3:12b wrote (13 and 100), because a
  judge may treat its own text differently; and a paired table against S24p's judge.
- **Expected beforehand:** 15 to 20 caught, 10 to 25 flagged; "fit" the likeliest verdict
  (40%), "misses" the least (5%).

From [`docs/results/citation-support-s24q/`](results/citation-support-s24q/)
([`summary.json`](results/citation-support-s24q/summary.json); every verdict, reason and
raw reply in [`answers.json`](results/citation-support-s24q/answers.json)):

| Measure | gemma3:12b (S24q) | qwen2.5:14b-8k (S24p) |
|---|---|---|
| **Primary 1:** catch-set answers caught | **6 of 23 (0.26**, exact 95% 0.10 to 0.48; at least 17 needed), on 4 of their 15 questions | 14 of 23 (0.61), on 11 |
| **Primary 2:** fully correct answers flagged `not_supported` | **2 of 178 (0.011**, 0.001 to 0.040) | 12 of 178 (0.067) |
| Judge requests, errors, re-asks, largest prompt | 259, 0, 0, 1,104 tokens (+ 512, under 4,096) | 259, 0, 0, 1,280 (under 8,192) |
| Verdicts on the 259 judged citations | 248 supported, 11 not supported, **0 unclear** | 210, 41, 8 |
| **Secondary:** without gemma3:12b's answers: caught; flagged | 5 of 13; 1 of 100 → "misses" (at least 10 of 13 needed) | 9 of 13; 7 of 100 |
| gemma3:12b's own answers: caught; flagged | 1 of 10; 1 of 78 → "misses" | 5 of 10; 5 of 78 |
| By generator (first seen): caught; flagged | llama3.1:8b 3 of 7, 1 of 64; gemma3:12b 1 of 10, 1 of 78; sailor2:8b 2 of 6, 0 of 36 | 4 of 7, 5 of 64; 5 of 10, 5 of 78; 5 of 6, 2 of 36 |
| Paired, catch set: both, gemma only, qwen only, neither | 6, **0**, **8**, 9 (exact McNemar p = 0.008) | |
| Paired, flags: both, gemma only, qwen only, neither | 2, 0, 10, 166 (p = 0.002) | |
| Fully correct answers whose every citation is a gold clause, flagged | 0 of 166 | 8 of 166 |

**The registered verdict is "misses": with gemma3:12b as the judge the check caught 6 of the
23**, far under the 17 needed, and under S24p's 14. It also misses without gemma3:12b's own
answers (5 of 13), so self-judging doesn't explain it, though gemma3:12b caught only 1 of the
10 wrong answers it had written itself. Every answer it caught, qwen2.5:14b-8k had caught too;
it caught none of qwen's 9 misses and lost 8 of its catches. It flagged almost nothing: 2 of
178, and 11 of 259 citations in all. As registered, at this size (23 answers on 15
questions), changing the judge to gemma3:12b doesn't close S24p's gap; the next suspect is the
check itself (the judge sees only the cited clause; the prompt's rule on restated clauses).
That is one other judge, from one other family: it says nothing about judges in general. The expectation written beforehand
was wrong: gemma3:12b was the more lenient judge here, not the stricter one. Nothing in the
default pipeline changes; S24p's verdict stands as it was.

**Post hoc, read by Claude after the run, knowing the verdicts** (not blind, no person has
checked it, not part of the rule). gemma3:12b's reasons on the 17 misses compare what the
clause says with what the statement says ("the excerpt states …, which aligns with the
answer's claim"); only one mentions the question (ho-id-11, below), and that one bridges the
gap by inference; none asks whether the clause is about what the question asks, which the
prompt's rule makes the test (a clause restated correctly for a question it isn't about is
`not_supported`). In three it says itself that it accepts by inference what the clause
doesn't say: sailor2:8b's en-26 ("implies the ability to file a complaint, although it
doesn't explicitly use that term"; Pasal 12 ayat (1) is the right to sue), sailor2:8b's en-14
(Pasal 74's two-year adjustment "implies the law comes into force after that two-year
period", though the clause opens "when this law comes into force" and Pasal 76 puts that on
enactment) and gemma3:12b's ho-id-11 (Pasal 35 is the controller's duty; "while it doesn't
explicitly mention processors … the controller's obligations inherently extend"; the answer's
"yes" is right, but by Pasal 52, which the judge didn't see). In two it reads into the clause
something it doesn't hold: sailor2:8b's ho-id-18, where it says Pasal 20 ayat (2) "explicitly
excludes using visual data (like camera recordings) to identify individuals without explicit
consent or other listed justifications"; the clause lists the bases for processing and says
nothing about cameras (the answer's "No" is wrong: Pasal 17 ayat (2) exempts crime prevention
and law enforcement from Pasal 17 ayat (1)'s no-identification rule); and sailor2:8b's
ho-id-15, where Pasal 71 ayat (4) "explicitly states" the rule for "a corporation's assets";
the clause is about any convicted person, and a corporation's substitute penalty is Pasal 72
ayat (1)'s freeze on its business. In at least two more it calls a clause direct support for a
claim it doesn't make: llama3.1:8b's id-12 (Pasal 44 ayat (1)'s ground for *destroying*
unlawfully obtained data taken as a limit on erasure) and llama3.1:8b's en-09 (Pasal 23, on contract
clauses void without explicit consent, taken as support for "no" to legitimate interests,
which Pasal 20 ayat (2) huruf f allows). Of the 2 flags, S24p's reading had already called llama3.1:8b's ho-en-10 a real error
(Pasal 51 ayat (6) is about processing outside instructions) and gemma3:12b's en-06 a false
alarm (the judge tied `[Pasal 41 ayat 2]` to the 3 × 24 hours sentence before it); gemma3:12b's
reasons repeat both readings. gemma3:12b fenced only 27 of its 259 replies, against all 866
of its judge replies in llm-evalkit; the parser read both shapes and nothing was re-asked.

**What it shows, and what it doesn't.** On these answers, with this prompt, swapping the
14B Qwen judge for gemma3:12b made the check much less sensitive, not more (6 caught against
14, none gained). By the post hoc reading above, gemma3:12b passes clauses that say the right
thing about the wrong question; that fits the post hoc reading of S24p's misses (6 of 9 were
clauses restated for a question they don't answer), and both readings point, as the
registered one does, at the check itself rather than at which judge runs it. One other,
slightly smaller judge from one other family, on 23 answers, can't settle that. It doesn't
show that every other judge would do the same, or that gemma3:12b is a weak judge in general
(in llm-evalkit it was the stronger one, on a different task and prompt). The answers and
S24p's verdicts were seen before the run, and the judge was chosen after S24p failed; beyond
that choice nothing that decided the outcome could be tuned to them, and the result went
against the expectation written down. One judge, one prompt,
one server build; no person labelled anything.

**How it ran** (excerpts of the local logs in
[`run-log.txt`](results/citation-support-s24q/run-log.txt)). 02:58:47 to 03:03:33 local
time (UTC+7) on a private Ollama 0.40.18 server (port 11435, `LLAMA_ARG_CACHE_RAM=0`,
`OLLAMA_MAX_LOADED_MODELS=1`, no `OLLAMA_CONTEXT_LENGTH`; the log shows "prompt cache is
disabled" and `n_ctx = 4096` for the one model load, and no request truncated), Docker down,
11434 untouched. One attempt, final: started 19:58:50Z, finished 20:03:30Z (4 min 40 s for 259
requests); the watchdog line (`watchdog: none`) was pushed before `answers.json` was opened.
Committed memory: 17.2 GB before (gate at most 20.0), peak **29.26 of 39.1 GB** with the judge
loaded, 17.25 GB after; RAM in use under 15.4 GB. Departures from the registration's text:
none in the rule or the inputs.
`uv run python scripts/citation_support_s24q.py summary` rebuilds `summary.json` from
`answers.json` without a model.

## A revised question for the check, tested on fresh answers

S24p and S24q pointed at the check itself (what the judge is asked and what it is shown)
rather than which model judges: by Claude's post hoc, non-blind reading the judge compares
the cited clause with the answer's statement but rarely asks whether the clause is about what
the *question* asks. This test (S24r) rewrote the question (what the judge is shown is
unchanged) and tested it on **fresh answers nobody had read**, with S24p's judge
(qwen2.5:14b-8k), server build, code-made catch set and bar.

**The revised question** ([`src/pdp_rag_eval/support_s24r.py`](../src/pdp_rag_eval/support_s24r.py);
`support.py` is not edited): a citation is right only if the excerpt (1) is about what the
question asks and (2) says what the answer says where it cites it, checked in that order; the
judge names the point the question asks about and the point the excerpt is about, and is told
what counts as a different point (another right or duty, another party, another step of the
same process, a duty where a sanction is asked about, a general rule where a special case is).
Everything else is S24o's check: the same inputs, verdicts, flag and parser.

**How it was developed, on answers already read (in sample).** Three versions were run on
S24p's 312 answers with the same judge, every verdict kept in
[`docs/results/citation-support-s24r-dev/`](results/citation-support-s24r-dev/); the
rule for picking one (most catches among versions flagging at most 17 of 178) was written down
after v1's numbers and before v2 ran:

| Version (dev set: S24p's answers) | Caught (of 23) | Fully correct flagged (of 178) |
|---|---|---|
| S24o's question (S24p's run) | 14 | 12 |
| **v1**: the two steps and the two named points | **17** | **14** |
| v2: keep every detail of the question; a rule limited to another case is a different point | 19 | 19 |
| v3: v2, but a rule that covers the case asked about is about it | 17 | 20 |

v1 was frozen: the only version within 17 flags, and exactly at S24p's bar on the dev set,
with no margin. Pushing for more catches (v2, v3) cost more flags of fully correct answers
than it gained in catches.

**The rule, pushed before the fresh answers existed**
([`docs/prereg-s24r-revised-question.md`](prereg-s24r-revised-question.md), part 1 in
`b3115c7` with the frozen prompt's hash `a74982b2…`; part 2, with the counts and both prompt
hashes, in `d29bb9c` before any test judge request; `run` refuses unless HEAD is on
`origin/main`, and the start line names `d29bb9c`):

- **The answers:** three generators never used in this repository, **llama3.2:3b**,
  **qwen2.5:3b** (the judge's family) and **gemma3:4b**, each answering the 110 questions with
  S24p's prompts byte for byte (hash `1b030262…`), committed and pushed unread (`ad6f7d6`).
- **Sets, by S24p's code:** a catch set of **22** answers on 16 questions (21 citing no gold
  article, 1 citing a real clause for an unanswerable question; 14 of the 22 are gemma3:4b's)
  and **113** fully correct answers on 73 questions. Both above S24p's "too few to tell" floors
  (10 and 40).
- **Verdict:** S24p's integers as shares: "fit as a screen" at 17/23 of the catch set or more
  (here 17 of 22) and at most 10% of the fully correct answers flagged (11 of 113);
  "misses" at 10/23 or less (9 of 22).
- **Secondary:** S24o's question on the same fresh answers with the same judge, run after the
  primary, and a paired table (exact McNemar, descriptive).
- **Expected beforehand:** "partial" a little more likely than "fit"; flags 5 to 10%; the
  original question catching fewer.

From [`docs/results/citation-support-s24r/`](results/citation-support-s24r/) and
[`citation-support-s24r-original/`](results/citation-support-s24r-original/)
(`summary.json` and every verdict, reason and raw reply in `answers.json`; the answers in
[`new-answers-s24r/`](results/new-answers-s24r/)):

| Measure | Revised question (primary) | S24o's question (secondary) |
|---|---|---|
| **Catch-set answers caught** | **17 of 22 (0.77**, exact 95% 0.55 to 0.92; at least 17 needed), on 13 of their 16 questions | 16 of 22 (0.73), on 12 |
| **Fully correct answers flagged `not_supported`** | **13 of 113 (0.115**, 0.06 to 0.19; at most 11 allowed), on 12 of their 73 questions | 12 of 113 (0.106) |
| Registered verdict | **"catches, but flags too many correct answers"** | "partial" |
| Judge requests, errors, re-asks, largest prompt | 180, 0, 0, 1,520 tokens (+ 512, under 8,192) | 180, 0, 0, 1,391 |
| Verdicts on the 180 judged citations | 131 supported, 47 not supported, 2 unclear | 126, 46, 8 |
| By generator: caught; flagged | llama3.2:3b 2 of 3, 1 of 17; qwen2.5:3b 4 of 5, 3 of 30; gemma3:4b 11 of 14, 9 of 66 | 2 of 3, 0 of 17; 5 of 5, 5 of 30; 9 of 14, 7 of 66 |
| Fully correct answers citing only gold clauses, flagged | 8 of 104 | 7 of 104 |
| **Paired:** catches both, revised only, original only, neither | 15, 2, 1, 4 (exact McNemar p = 1.0) | |
| **Paired:** flags both, revised only, original only, neither | 9, 4, 3, 97 (p = 1.0) | |

**The registered verdict is "catches, but flags too many correct answers".** The catch half
met the bar on fresh answers (17 of 22, exactly the 17 needed, as on the dev set); the flag half
didn't: 13 of 113, two over the 11 allowed. So the revised question doesn't meet S24p's bar on
answers nobody had read, and, as registered, neither check is recommended as a screen.
Nothing in the default pipeline changes. S24o's question on the same answers came out
"partial" (16 of 22, 12 of 113), so on these answers the original was one catch short and
also one flag over. **The two questions did not differ measurably**: they agree on 19 of the
22 catch-set answers and 106 of the 113 fully correct ones, and the differences (2 against 1
catches, 4 against 3 flags) are far from significant; with 22 answers only a large
difference could show, so this doesn't show the two are equally good either. The dev set's
gain (17 against 14, 4 against 1) was not repeated (2 against 1); in-sample development may
explain part of that, and the other, smaller generators the rest, and this test can't tell
the two apart. The fresh catch set also looked easier than S24p's for both questions (16 of
22 for S24o's question, against 14 of 23 on S24p's, itself a difference within noise), so the
fresh answers are not like-for-like with the dev set. **The expectation written beforehand
was wrong** on the flags (11.5%, expected 5 to 10%) and on S24o's question (16 of 22 caught,
expected about 0.45 to 0.65 of the catch set; the paired table's 2 against 1 goes the
expected way, but is too few to mean anything); the verdict it got was the one given 10%
beforehand.

**Post hoc, read by Claude after the runs, knowing the verdicts** (not blind, no person has
checked it, not part of the rule). **The 5 misses**: 4 cite a clause for the wrong point, the
same misses as before: llama3.2:3b's en-07 (Pasal 55 ayat (1), controller-to-controller
transfer, for portability, which is Pasal 13), gemma3:4b's id-17 (Pasal 22 ayat (4) again)
and en-29 (Pasal 33's grounds for refusing access to *change* data given as grounds for
refusing to *restrict* processing), qwen2.5:3b's en-14 (Pasal 74's transition period for "when
does the law come into force", Pasal 76; `unclear` here, caught by S24o's question); and 1 is
borderline: gemma3:4b's id-07 cites Pasal 13 ayat (1), the right to obtain one's data in a
usable format, for a copy of one's data, which the gold annotation puts in Pasal 7. The two
named points show how: in two misses the judge described the clause as if it were about the
question (en-29's Pasal 33 as "lawful refusal to restrict data processing", en-14's Pasal 74
as "when the law comes into force"), and in two it named different points and still answered
`supported` (en-07: "data portability to new provider" against "data transfer to another data
controller"; id-17). The same happened on a flagged answer: in gemma3:4b's id-23 it named
deleting data against stopping processing (in Indonesian) and still passed Pasal 40 ayat (2). Making it
name the points didn't make it act on them. **The 13 flags**: 6 are real errors every code check passes
(gemma3:4b's id-03, the general scope of Pasal 2 ayat (1) for a personal phone book, which
ayat (2) exempts; id-18, a fragment that never states the consequence; id-23, S24o's "delete
within 3 × 24 hours" error again, though flagged on the other citation; ho-en-03, "recorded
consent is weaker", where Pasal 22 ayat (3) gives it the same force; and two right conclusions
on the wrong clause: qwen2.5:3b's id-26, the 2% fine cited to Pasal 57 ayat (1) not ayat (3),
and gemma3:4b's ho-en-10, Pasal 51 ayat (1) for what ayat (3) says), **5 are false alarms**
(llama3.2:3b's ho-en-08 and gemma3:4b's id-22 and en-25: a clause faulted for not answering a
part of the question another clause, or nothing, was cited for; gemma3:4b's en-17, "10 times
the maximum fine" faulted for "not comparing" with individuals; qwen2.5:3b's ho-en-04, a
correct extra statement on consent) and 2 are borderline (qwen2.5:3b's id-22, one bracket at
the end of a list answer whose who-and-when come from ayat (1); gemma3:4b's id-25, the
recipient's duty stated where Pasal 55 ayat (2) binds sender and recipient). So about 5 of 113
are false alarms (about 4%); 3 of the 5 are the new prompt's (ho-en-08, en-17, en-25): the
judge faults a clause for not covering *all* of the question, even, in en-25, where the
answer cites another clause for the rest, which the prompt says doesn't count. A second,
equally post hoc read (a fresh Claude reviewer, also not blind) would move gemma3:4b's id-22
to borderline: its flag is on ayat (3), wrongly, but its first sentence puts the public on
ayat (1)'s 3 × 24-hour list, where ayat (3) says only "in certain cases" and sets no deadline. Of the 4 flags only the revised question raised, 3 are
false alarms (ho-en-08, en-17, en-25) and 1 a real error (id-03).

**What it shows, and what it doesn't.** Asking the question first made no measurable
difference to what this judge does: on fresh answers it caught and flagged about as S24o's
question did (only a large difference could have shown), and, by the post hoc reading above,
on the misses its own named points either misdescribed the clause or were ignored. On the
dev set the revised wording gained catches at the cost of flags; on fresh answers the net
difference was one catch and one flag, and the bar (both halves at once) was missed on the
flag side, by two answers. With 22 and 113
answers, a difference of one or two answers decides the verdict, and the catch set leans on
gemma3:4b (14 of 22). The questions, gold annotations and contexts are S24o's; the generators
are smaller (3 to 4B) than the dev set's (8 to 12B), so "fresh" and "other generators" are
mixed again; qwen2.5:3b is the judge's family. One judge, one server build; no person labelled
anything.

**How it ran** (excerpts of the local logs in
[`run-log.txt`](results/citation-support-s24r/run-log.txt)). 2026-12-17, on a private
Ollama 0.40.18 server (port 11435, `LLAMA_ARG_CACHE_RAM=0`, `OLLAMA_MAX_LOADED_MODELS=1`; the
log shows "prompt cache is disabled" for every load), 11434 untouched with nothing loaded, no
other `llama-server.exe`, Docker down, both memory watchdogs running. Development 03:16 to
03:34 local time (UTC+7); generation 03:36:53 to 03:38:37 (4,096-token context, the largest
prompt and reply 1,985 tokens); the revised arm 20:41:43Z to 20:45:25Z, the original arm
20:46:09Z to 20:48:50Z, one attempt each, final, one judge load each (`n_ctx = 8192`, 360 slot
lines each, none truncated), each `watchdog: none` pushed before its `answers.json` was opened.
Committed memory: 17.2 to 17.5 GB before each judge run (gate at most 28.0), peak **29.06 of
39.1 GB** with the judge loaded (dev v3), 17.0 GB after; RAM in use under 14.7 GB all night
(the RAM watchdog's last logged peak 14.37 GB).
Departures from the registration's text: none in the rule or the inputs.
`uv run python scripts/citation_support_s24r.py summary --arm original`, then `summary`,
rebuild both `summary.json` files from `answers.json` without a model.

## More shown to the judge, tested on fresh answers

S24r's rewording of the judge's question made no measurable difference, and the README named
the other untried lever: **what the judge is shown**. S24o's check shows the judge the
question, the whole answer, the brackets and only the cited clause's text, so it can't see
which part of the answer another citation covers, and a clause that says "sanksi
administratif sebagaimana dimaksud pada ayat (1)" doesn't say what it is about without the
clause it points to. This test (S24s) kept S24o's question word for word and showed the judge
more, on **fresh answers nobody had read**, with S24p's judge (qwen2.5:14b-8k), server build,
code-made catch set and S24r's bar.

**What the judge is shown** ([`src/pdp_rag_eval/support_s24s.py`](../src/pdp_rag_eval/support_s24s.py);
`support.py` is not edited): for each cited clause, besides S24o's four parts, the text of
every other clause the same answer cites (`<other_cited>`) and of the clauses the cited
clause refers to with "sebagaimana dimaksud dalam|pada …" (`<referenced>`; one level, ranges
skipped, nothing shown twice), each block only when it has something in it. The system prompt
is S24o's plus one sentence, the two new tags in its list of tags, and one rule saying what the blocks are for ("use them only to see
which part of the answer each excerpt is cited for … neither makes this excerpt support what it
doesn't say itself"); the verdict definitions and the closing request are S24o's, unchanged.

**Developed on answers already read (in sample).** One version, run on S24p's and S24r's
answers with the same judge (every verdict in
[`docs/results/citation-support-s24s-dev/`](results/citation-support-s24s-dev/)), frozen
by a rule written down before it ran (at most 29 of 291 flagged, at least as many catches as
S24o's check):

| Dev set | S24o's check (the earlier runs) | More shown (v1) |
|---|---|---|
| S24p's 312 answers | 14 of 23 caught, 12 of 178 flagged | 19 of 23, 16 of 178 |
| S24r's 297 answers | 16 of 22, 12 of 113 | 17 of 22, 12 of 113 |
| Pooled | 30 of 45, 24 of 291 | **36 of 45, 28 of 291** |

The registration already warned that these numbers overstate what was shown: 192 of the 439
requests carried neither block, and 3 of the 6 catches gained were on answers whose requests
carried none, so the added prompt lines alone, or a fresh model load, moved this judge.

**The rule, pushed before the fresh answers existed**
([`docs/prereg-s24s-what-the-judge-is-shown.md`](prereg-s24s-what-the-judge-is-shown.md),
part 1 in `4c7d5a2` with the frozen prompt's hash `e6e2a0a7…`; part 2, with the counts and both
prompt hashes, in `0615cba` before any test judge request; `run` refuses unless HEAD is on
`origin/main`, and the start line names `0615cba`):

- **The answers:** four generators never used in this repository, pulled for this test:
  **mistral:7b**, **aya-expanse:8b**, **granite3.3:8b** and **phi4-mini:3.8b**, none of them
  of the judge's family, each answering the 110 questions with S24p's prompts byte for byte
  (hash `1b030262…`). Generation started about 5 min 20 s after part 1's push (by GitHub's
  clock, the PC's corrected by its measured 90 s offset; S24r's started 9 s after, too close
  to call), and the answers were committed and pushed unread (`44e5233`).
- **Sets, by S24p's code:** a catch set of **45** answers on 22 questions (all citing no gold
  article; none citing a clause for an unanswerable question) and **190** fully correct answers
  on 78 questions; 426 distinct answers, 512 judge requests per arm.
- **Verdict:** S24r's rule: "fit as a screen" at 17/23 of the catch set or more (here 34 of 45)
  and at most 10% of the fully correct answers flagged (19 of 190); "misses" at 10/23 or less
  (19 of 45).
- **Secondary:** S24o's check, unchanged, on the same fresh answers with the same judge, run
  after the primary, and a paired table (exact McNemar, descriptive).
- **Expected beforehand:** the variant catching about 0.65 to 0.8 of the catch set and S24o's
  check about 0.6 to 0.75, flags 7 to 12% for both; in the paired table two to four catches
  against zero to two, flags moving both ways about equally, and "can't be told apart" most
  likely.

From [`docs/results/citation-support-s24s/`](results/citation-support-s24s/) and
[`citation-support-s24s-original/`](results/citation-support-s24s-original/)
(`summary.json` and every verdict, reason and raw reply in `answers.json`; the answers in
[`new-answers-s24s/`](results/new-answers-s24s/)):

| Measure | More shown (primary) | S24o's check (secondary) |
|---|---|---|
| **Catch-set answers caught** | **41 of 45 (0.91**, exact 95% 0.79 to 0.98; at least 34 needed), on 21 of their 22 questions | 41 of 45 (0.91), on 21 |
| **Fully correct answers flagged `not_supported`** | **32 of 190 (0.168**, 0.12 to 0.23; at most 19 allowed), on 27 of their 78 questions | 27 of 190 (0.142, 0.10 to 0.20), on 24 |
| Registered verdict | **"catches, but flags too many correct answers"** | "catches, but flags too many correct answers" |
| Judge requests, errors, re-asks, largest prompt | 512, 0, 0, 2,307 tokens (+ 512, under 8,192) | 512, 0, 0, 1,558 |
| Verdicts on the 512 judged citations | 296 supported, 194 not supported, 22 unclear | 319, 178, 15 |
| By generator: caught; flagged | mistral:7b 6 of 6, 9 of 41; aya-expanse:8b 11 of 12, 6 of 44; granite3.3:8b 11 of 12, 10 of 46; phi4-mini:3.8b 13 of 15, 7 of 59 | 6 of 6, 6 of 41; 10 of 12, 6 of 44; 12 of 12, 9 of 46; 13 of 15, 6 of 59 |
| Fully correct answers citing only gold clauses, flagged | 16 of 167 | 14 of 167 |
| `unclear` counted as a catch / a flag | 42 of 45; 40 of 190 | 43 of 45; 32 of 190 |
| Verdicts by language (supported, not supported, unclear; the 16 citations of clauses the law doesn't have counted as not supported) | Indonesian 115, 100, 11; English 181, 110, 11 | Indonesian 126, 91, 9; English 193, 103, 6 |
| Requests carrying `<referenced>`, `<other_cited>`, neither | 135, 323, 120 (of 512; 66 carry both) | none (S24o's prompt) |
| **Paired:** catches both, more shown only, S24o's only, neither | 40, 1, 1, 3 (exact McNemar p = 1.0) | |
| **Paired:** flags both, more shown only, S24o's only, neither | 24, 8, 3, 155 (p = 0.23) | |

**The registered verdict is "catches, but flags too many correct answers", for both checks.**
The catch half met the bar with room to spare (41 of 45, 34 needed), the flag half missed it
(32 of 190, 19 allowed), so showing the judge more doesn't meet the bar on answers nobody had
read, and, as registered, no check is recommended as a screen. Nothing in the default pipeline
changes. **The two checks can't be told apart**: they agree on 43 of the 45 catch-set answers
(one caught only by each) and on 179 of the 190 fully correct ones; the variant flagged 8 that
S24o's check didn't and 3 the other way (p = 0.23), so if anything it flags more, but with
these numbers that is not shown either. The dev set's gain (6 catches against 0) was not
repeated (1 against 1). **The expectation written beforehand was wrong** on the catches (0.91
for both, expected about 0.65 to 0.8 and 0.6 to 0.75) and on the flags (16.8% and 14.2%,
expected 7 to 12%); the verdict that came out was the one given 25%. The paired expectation
was wrong on the catches (1 against 1: the variant's 1 was below the two to four expected;
S24o's check's 1 was within the zero to two) and on the
flag split (8 against 3, expected about even), and right that neither p would fall below
0.05. The fresh catch set was
much easier than S24p's for S24o's check too (41 of 45 here, 14 of 23 there), so both checks met the catch half on these answers and it can't be credited to what was
shown, and the four generators are not
like-for-like with the dev set's.

**Post hoc, read by Claude after the runs, knowing the verdicts** (not blind, no person has
checked it, not part of the rule). **The 4 misses** all cite a clause for the wrong point:
aya-expanse:8b's en-02 (Pasal 19 and Pasal 2 ayat (1) for what "every person" covers, which
Pasal 1 defines; `unclear` in both arms), granite3.3:8b's en-07 (Pasal 55 ayat (1),
controller-to-controller transfer, for portability: passed again, as on every en-07 answer
citing it in S24p and S24r, though this run did fault it on mistral:7b's en-07;
S24o's check caught this answer only through its other citation, Pasal 56 ayat (5), whose
statement is right), and phi4-mini:3.8b's id-17 (Pasal 46 ayat (2), what a breach notice
contains, for what must be explained when asking consent; the judge: "aligns with … when
seeking their consent") and ho-id-14 ("no additional penalty besides prison and fines [Pasal
68]", where Pasal 69 provides them). S24o's check missed three of these and aya-expanse:8b's
id-27 (Pasal 60, the authority's powers, for who forms it and to whom it reports), which the
variant caught. **The 32 flags**: 16 are real errors that every code check passes, 11 false
alarms, 5 borderline. The real errors: ten wrong or incomplete answers (mistral:7b's id-23, "delete within
3 × 24 hours" again; aya-expanse:8b's en-22, "no exceptions", where Pasal 50 makes some;
its ho-en-08, "no mention of telling you", where Pasal 48 ayat (4) requires it; aya-expanse:8b's
and granite3.3:8b's en-24, which miss Pasal 56 ayat (4)'s consent route; granite3.3:8b's en-20,
"no", where Pasal 46 ayat (3) says yes in certain cases; its id-26, an invented Rp4 billion
cap; mistral:7b's ho-id-13, an invented list of the public's roles; phi4-mini:3.8b's id-08,
Pasal 68's text under the label Pasal 6; granite3.3:8b's id-06, whose only conclusion is the
bracket Pasal 4 ayat (2) huruf f, personal financial data, a specific category, where combined
data are ayat (3) huruf f, general data) and six right conclusions on the wrong clause
(ho-en-10 by three generators, Pasal 51 ayat (1) or (6) for what ayat (3) says; granite3.3:8b's
ho-id-20, Pasal 67 ayat (1) for the penalty in ayat (3); mistral:7b's ho-en-20, Pasal
56 ayat (1) given ayat (2)'s condition; aya-expanse:8b's en-21, Pasal 48 ayat (4)'s notice on
dissolution cited for a merger, flagged by the variant only, plausibly because `<referenced>`
showed the judge ayat (3)). **Six
of the 11 false alarms are the failure `<other_cited>` was built for**: a clause faulted for a
part of the answer another cited clause covers, with that clause shown (mistral:7b's id-13,
en-06, ho-en-04 and ho-en-16, granite3.3:8b's id-10, and phi4-mini:3.8b's en-05, flagged by the
variant only); the other five misread or over-read a correct statement (mistral:7b's ho-id-04,
aya-expanse:8b's ho-id-16, phi4-mini:3.8b's ho-id-17, and ho-en-19 by granite3.3:8b and
phi4-mini:3.8b). Borderline: mistral:7b's id-25 (the recipient's duty, where Pasal 55 ayat (2)
binds sender and recipient), granite3.3:8b's en-30 (the right month, garbled), ho-en-12 by
granite3.3:8b and phi4-mini:3.8b (Pasal 57 ayat (2)'s sanctions, with the link to the impact
assessment in ayat (1)) and phi4-mini:3.8b's id-19 (one bracket for two statements, one of them
from Pasal 4). By this reading, S24o's check's 27 flags are 14 real errors, 9 false alarms and
4 borderline. **Of the 8 flags only the variant raised**, 3 are real errors (mistral:7b's id-23,
aya-expanse:8b's en-21, granite3.3:8b's ho-en-10), 4 false alarms and 1 borderline, and 4 of the
8 are on answers whose requests carried no block, where only the added prompt lines differ; of
the 3 only S24o's check raised, 2 are false alarms the shown clauses plausibly cleared
(aya-expanse:8b's id-18, where Pasal 22 ayat (5) says what the judge had faulted ayat (4) for
not saying; phi4-mini:3.8b's id-24, now `unclear`) and 1 a real error the variant passed
(granite3.3:8b's id-23, the 3 × 24-hour error again). Request by request, the verdict changed
on 51 of the 392 requests with a block (13%) and on 7 of the 120 without (6%).

**What it shows, and what it doesn't.** With this judge, showing it the answer's other cited
clauses and the clauses a cited clause points to made no measurable difference on fresh
answers: the same catches, and flags that differ by a few answers either way (8 against 3),
which a test of this size can't separate from chance. By the post hoc reading, on the false alarms it was built for, the judge still faulted clauses for parts that other, shown clauses cover. Both checks met the
catch half on these answers and both missed the flag half, and by the post hoc reading about
half of each check's flags on "fully correct" answers are real errors the code checks pass,
which the bar counts as costs; that is a limit of the bar (no person labelled the flags), not
a reason to read the verdict differently. The secondary arm is S24o's check, not "the same
system prompt with nothing shown", so what was shown and the added prompt lines are not
separated (the variant-only flags on answers without a block show that the added lines, or a
fresh model load, move this judge). The reference reading skips a whole reference that contains "sampai dengan", so Pasal
50 ayat (1)'s list (with a range of points inside it) shows nothing, and a referenced whole
article can repeat clauses already shown (one test request, ho-en-17's Pasal 73, repeats Pasal
71 ayat (3) and (4)); no test answer cites Pasal 50; one dev
answer (sailor2:8b's id-02, in S24p's catch set) cites its ayat (1), and the variant caught it
anyway. One judge, one server build, gold annotations by Claude, and generators (3.8 to 8B)
other than the dev set's; the catch set has no answer to an unanswerable question; no person
labelled anything.

**How it ran** (excerpts of the local logs in
[`run-log.txt`](results/citation-support-s24s/run-log.txt)). 2026-12-17, on a private
Ollama 0.40.18 server (port 11435, `LLAMA_ARG_CACHE_RAM=0`, `OLLAMA_MAX_LOADED_MODELS=1`; the
log shows "prompt cache is disabled" for every load), with the main server on 11434 not
running and not touched, no other `llama-server.exe`, Docker and WSL down, the GPU lock held
and both memory watchdogs running (neither acted). Development 06:54 to 07:01 local time
(UTC+7); generation 07:08:48 to about 07:15 (4,096-token context, the largest prompt and reply
2,434 tokens); the primary arm 00:16:44Z to 00:25:44Z, the secondary 00:26:44Z to 00:34:38Z,
one attempt each, final, one judge load each (`n_ctx = 8192`, 1,024 slot lines each, none
truncated), each `watchdog: none` pushed before its `answers.json` was opened. Committed memory
about 17.0 GB before each judge run (gate at most 28.0), peak **28.65 of 39.1 GB** with the
judge loaded (the dev run), 17.0 GB after; RAM in use at most 14.9 GB. Departures from the
registration's text: none in the rule or the inputs.
`uv run python scripts/citation_support_s24s.py summary --arm original`, then `summary`,
rebuild both `summary.json` files from `answers.json` without a model.

## The README's limits entry

- **Not legal advice.** More than one golden answer in four misses a valid gold citation
  (17 of 60), and some wrong answers read as confident (see the five worst). Every citation
  should be checked against the law; the page marks the ones that don't exist or weren't
  retrieved, but it can't tell a real clause cited for the wrong point (id-17, and the 8k
  run's id-19, there). A judge's check of saved answers
  [catches most of the known cases](#a-check-of-what-an-answer-says-measured) (in sample,
  on cases read before its prompt was written), but not id-17, and it isn't on the page.
  On [new answers nobody had read](#the-same-check-on-answers-nobody-had-read-measured) it
  caught only 14 of 23 (S24p, "partial"), so it is not recommended as a screen.
  With gemma3:12b as the judge [it caught 6](#the-same-check-with-another-judge-measured)
  (S24q, "misses"). A [revised question](#a-revised-question-for-the-check-tested-on-fresh-answers)
  caught 17 of 22 on fresh answers but flagged 13 of 113 correct ones (S24r, "catches, but
  flags too many"), not measurably different from the original. Showing the judge the
  answer's other cited clauses and the clauses a cited one refers to
  ([S24s](#more-shown-to-the-judge-tested-on-fresh-answers)) caught 41 of 45 on fresh answers
  but flagged 32 of 190, which S24o's check on the same answers can't be told apart from (41,
  27). No person has labelled the flags yet: that test (S24u) is registered and waits for the
  owner.
