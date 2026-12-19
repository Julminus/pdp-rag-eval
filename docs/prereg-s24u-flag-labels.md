# S24u pre-registration: does the citation check flag what a person would? Written before the labels (2026-12-20)

**Ahmad: if you are going to do the labelling, read only section 0 below ("How to run") until
you have downloaded the finished CSV, and stop at the line after it.** The rest says what is
expected and how the sample and the planted citations were made, which would unblind you.

## 0. How to run (for Ahmad: read only this section until the CSV is downloaded)

1. Open `labels-for-ahmad\pdp-flags-check.html` (in the sprint folder, next to this
   repository) in a browser; it works offline. If it's missing, make it again from this
   repository: `uv run python scripts/flag_labels.py page --out ../labels-for-ahmad/pdp-flags-check.html`.
2. Read the box at the top once (about 4 minutes), then mark every cited clause: `1`
   supported, `2` not supported, `3` unsure (each marks the outlined clause and moves to the
   next unmarked one), `n` next answer, `u` next answer with an unmarked clause, `e` a note.
   66 answers, 110 clauses, about 90 to 120 minutes; several sittings are fine: your marks
   are kept in that browser, and Download saves a backup you can open again.
3. Click **Download CSV** when the counter says 110 of 110. Until then don't open the
   results and code the page's "Keep it blind" paragraph lists, the git history,
   `docs/preregistrations.md`, the README's What's next, or the other sections of this file,
   and don't re-save the CSV in Excel.
4. From the `pdp-rag-eval` folder:
   `uv run python scripts/flag_labels.py lock <path to the downloaded CSV>` (it refuses an
   incomplete or wrong sheet and says why; use the newest download whose name has no
   `-PARTIAL`, and Chrome may have added ` (1)`), then run `git status` and commit the sheet
   alone: `git commit -m "data: S24u label sheet" -- docs/results/flag-labels-s24u/sheet.csv`,
   then `git push`. (A commit that carries any other file makes `analyse` refuse the sheet for
   good.)
5. Then `uv run python scripts/flag_labels.py analyse`. It writes
   `docs/results/flag-labels-s24u/result.json`; commit and push it (or ask a Claude session to
   do steps 4 and 5 and write the result into the README, quoting the registered reading).

*(Ahmad: stop here until the CSV is downloaded.)*

---

Committed and pushed **before the labelling page is published** (the page is written to
`labels-for-ahmad/pdp-flags-check.html`, outside this repository, only after this file is on
GitHub), so the analysis can't follow the labels. The code that draws the sample, writes the
page and analyses the sheet is `scripts/flag_labels.py` and `scripts/flag_labels.html` as
they are in the commit that first adds this file, which `analyse` checks (section 2). The
labelling is Ahmad's (a native Indonesian speaker, the repository's owner); until he has done
it this test is **registered, not yet run**.

## 1. Why, and the question

S24o's check asks a judge, one request per citation, whether the cited clause supports what
the answer says where it cites it. S24o to S24s measured it against two sets **made by code
from the gold annotations**, not by a person: a "catch set" (answers citing no gold article)
and "fully correct" answers (every code check passes), with S24o's bar: at least 11 of 15
(0.73) of the catch set caught and at most 10% of the fully correct answers flagged. On S24s's
fresh answers both checks met the catch half and missed the flag half ("catches, but flags too
many correct answers": the variant 41 of 45 and 32 of 190). Claude's post hoc reading of those
32 flags (not blind) called 16 of them real errors the code checks pass, 11 false alarms and 5
borderline: by that reading the bar counted about half of the flags as costs when they were
catches. S24s concluded that the next step is **a person labelling flags, not another
variant**. Nobody has labelled anything.

**Primary question:** measured against one person's citation-by-citation labels of a blinded,
stratified sample of S24s's answers, is S24s's check ("more shown", the registered primary
arm) fit as a screen: does it flag at least 11/15 of the answers the person marks not
supported (recall), while flagging at most 10% of the answers the person marks supported
(false-alarm rate)?

**Secondary, reported, not deciding:** the same for S24o's check on the same answers (S24s's
secondary arm); the share of flagged answers the person marks not supported (precision);
citation-by-citation agreement with each check (Cohen's kappa); agreement with Claude's post
hoc reading where one exists; how the person labels the code-made catch set and the "fully
correct" answers.

The two bars are S24o's, carried over: recall is the catch share (11 of 15), and the
false-alarm rate is the flag share, now over the answers a person calls supported instead of
the answers the code calls fully correct. The two are not the same population (a person may
call a "fully correct" answer not supported, and support an answer the code faults), so the
reading here is a reading of the check against a person, not a repeat of S24s.

## 2. The labelling (the data this test waits for)

- **Who:** Ahmad Dzulfikar, native Indonesian speaker; not a lawyer. One labeller, one pass;
  no second rater (a limit, section 7).
- **The answers:** S24s's 426 distinct answers (mistral:7b, aya-expanse:8b, granite3.3:8b and
  phi4-mini:3.8b, each on the 110 questions), with both arms' verdicts in
  `docs/results/citation-support-s24s/answers.json` (primary) and
  `docs/results/citation-support-s24s-original/answers.json` (S24o's check), pinned by the
  SHA-256 of each file's `answers` list as sorted JSON (`db0b1644...` and `e8a3ee3e...`; the
  script refuses others). **Population:** the 295 answers the judge decided: at least one
  citation, every citation judged. Left out: 87 refusals and 30 answers without a citation
  (nothing to check), and 14 answers citing a clause the law doesn't have, which the code,
  not the judge, flags.
- **Strata and sample** (`population()`, `draw()`): **post hoc**, the 40 answers that
  Claude's post hoc reading in the README's S24s section names (`POST_HOC` in the script; 33
  flagged by the primary, 4 supported, 3 unclear); **flagged**, the other 93 the primary flags
  `not_supported` (none of them "fully correct"; 39 in the code-made catch set); **not
  flagged**, the other 162 (155 `supported`, 7 `unclear`; 155 "fully correct"). A seeded draw
  (`random.Random(20261220).sample` on each stratum's sorted answer names, in that order)
  takes **12, 14 and 34 answers: 60 answers, 104 cited clauses** (18, 46 and 40). Why this
  allocation: about 110 clauses (about 10,700 words of questions, answers and law, folded
  referenced clauses included) is what 90 to 120 minutes buys; the post hoc stratum is oversampled so that Claude's reading can be checked on
  more than a handful; the not-flagged stratum is oversampled against the flagged one because
  a miss there is what recall rests on, and its answers cost about 1.2 clauses each against
  2.6. The flags are used only to stratify; every estimate below weights each answer by its
  stratum's population over its sample.
- **Planted controls** (`control_ok()`, `plant()`): 6 more answers, not in the sample, drawn
  with their own seed (20261221) from the population's answers to an answerable question with
  one citation, written plainly (`[Pasal 5]`, `[Pasal 5 ayat (2)]`, not as a link's text) and
  the article named nowhere else in the answer ("Pasal 5", "Article 5"); only answers to
  questions that no sampled answer answers, and one control a question (an answer beside
  another to the same question, citing another clause, would give it away). Each one's brackets are rewritten to a clause drawn at random from the law: of
  the same kind (a whole article for a whole article, a clause for a clause), not Pasal 1, and
  at least 10 articles away from the cited article and from every gold article of the
  question. The page shows the planted clause's text. **The check is valid only if at least 5
  of the 6 planted citations are marked `not supported`**; otherwise the registered reading
  is "invalid check" and nothing is read. The 6 are left out of every estimate. **Disclosed:**
  the controls were drawn three times, and the sample (which never depended on them) once
  with these strata. The first draw shared the sample's seed and (before the post hoc stratum
  existed) planted Pasal 54, the protection officer's monitoring duties, on an answer about a
  controller supervising its processors, too near the topic for a control, so the controls got
  their own seed. A reviewer then found five of the six drawn with it answering a question
  that a sampled answer also answered, and one carrying a link that hinted at the original
  article, so the two rules above were added and they were drawn again. Claude read the six in
  the key before this file was pushed: each planted clause is about something other than what
  the answer says where it cites it. Which they are is in `key.json`, not here.
- **The page** (`scripts/flag_labels.html`, written by `flag_labels.py page`): offline, one
  HTML file; a Content-Security-Policy blocks every network request. 66 answers in an order
  shuffled by the sample's seed, ids `a01` to `a66`. Per answer: the question, the answer as
  saved (with the planted brackets for a control), and per cited clause its brackets
  (highlighted in the answer), its text from `data/uu-27-2022.txt` with the six corrections
  (`law.load`; a whole article for a bare `[Pasal N]`), and, folded, the clauses its text
  refers to (`support_s24s.context`, one level). **Nothing about any model, flag or verdict**,
  and nothing that tells the strata or the controls apart (a test checks that the page names
  no model and no stratum, that its data names no answers folder, and that each answer carries
  only its id, language, question, answer and clauses). The page says that an automatic check marked some answers and
  not others, without saying which, and that a few answers carry a planted citation, without
  saying how many must be caught.
- **The marks**, one per cited clause: `supported` / `not supported` / `unsure`, and an
  optional note. The definitions on the page are S24o's verdict definitions, reworded for a
  person ("the clause says what those statements say, about the situation, party and right
  or duty the question asks about ... a statement that repeats the clause correctly but offers
  it as the answer to a question it is not about is not supported"; judge each clause only
  for the part it is cited for; completeness and the rest of the law don't matter). So the
  person applies the check's own rule: this measures agreement with a person applying it, not
  the legal correctness of the answers.
- **Blind.** Until the finished CSV is downloaded he must not open the check's results or the
  answers' files (`docs/results/citation-support*`, `new-answers*`, `flag-labels-s24u/`, whose
  `key.json` says which answer each page item is, its stratum and the controls), the README's
  sections on the citation check, LEARNING.md's S24 exercises, `scripts/flag_labels.py` and
  `tests/test_s24u.py`, the repository's commit history (`git log -p`, GitHub's commit pages,
  which show the key), `docs/preregistrations.md`, the README's What's next (both give the
  strata's sizes) or any section of this file but section 0. The write-ups of this session
  (PROGRESS.md, the overnight report) name no page item, sampled answer or control. He has read, or may have read, the README's S24o to S24s sections,
  which name some answers by generator and question id and quote a few; the page shows neither
  and the order is shuffled, but he may recognise an answer. If he does, that is reported with
  the result (a limit, not a change to the analysis).
- **The sheet:** a CSV, UTF-8 with a BOM, CRLF, header `item_id,verdict,note,page_sha256`, one
  row per cited clause (110, the controls included), verdict `supported`, `not_supported` or
  `unsure`, the page's hash on every row. **The first complete sheet is the registered one,
  and it is committed and pushed before it is analysed:** `lock` validates it and copies it to
  `docs/results/flag-labels-s24u/sheet.csv` (refused if that file exists; `.gitattributes`
  and the pre-commit hooks keep its bytes); it is committed alone and pushed; `analyse` reads
  only that copy, and only when git (not a shallow clone, `origin/main` present) shows it in
  exactly one non-merge commit across branches, remotes and tags, a commit that changes nothing
  else, unchanged since and contained in `origin/main`. **The analysis code and inputs are
  frozen at the registration:** `analyse` refuses if `scripts/flag_labels.py`, the page
  template, `scripts/citation_support.py`, `src/pdp_rag_eval`, the law's text, `data/golden`,
  the key, both arms' answers, `pyproject.toml` or `uv.lock` differ between the first commit
  that adds this file and the sheet's commit, or between the sheet's commit, HEAD and the
  working tree. It draws the sample and the page again and refuses unless they match the
  pinned hashes and the committed key; it writes only `docs/results/flag-labels-s24u/result.json`
  and refuses if that file exists or was ever committed. A later change of mind is a second,
  post hoc sheet reported beside the first, never in its place.

**Pinned:** page `15d29f9a311066666a12297be52cdb862c11da82f4a2f49fe4ebe290aad9201e` (SHA-256 of
the page's answers as sorted JSON; every CSV row carries it), key
`540a94f06b772584cdb7804d12152c8383401775935c984ff043680737505129`
(`docs/results/flag-labels-s24u/key.json`, as sorted JSON; it records the template's SHA-256
too, so the instructions the labeller saw are fixed with the data).

## 3. The analysis, fixed now

`uv run python scripts/flag_labels.py lock <sheet.csv>`, commit and push, then
`uv run python scripts/flag_labels.py analyse`. No model runs.

1. **Validate, refuse otherwise** (`lock`, again in `analyse`): the header exactly as above;
   4 fields a row; each of the 110 items once and no other; each verdict exactly one of the
   three (lower case, no spaces; an empty verdict is refused, so a partial sheet is); the
   page's hash on every row; readable UTF-8 CSV. On a problem nothing is written; the error
   gives the number of problems and the first 20.
2. **Controls.** Fewer than 5 of the 6 planted citations marked `not_supported`: **"invalid
   check"**, nothing read (the controls' marks and the counts of citation marks are still
   recorded).
3. **Answer labels.** An answer is **not supported** if any of its citations is marked `not
   supported`; else **unsure** if any is marked `unsure`; else **supported**. A check flags an
   answer when its flag is `not_supported` (as in S24o to S24s: `unclear` is not a flag).
4. **Estimates, per check.** Each sampled answer weighs N_h / n_h (its stratum's population
   over the stratum's sampled answers, unsure ones included). Over the answers labelled
   supported or not supported (unsure ones left out): **recall** = weighted flagged and not
   supported / weighted not supported; **false-alarm rate** = weighted flagged and supported /
   weighted supported; **precision** = weighted flagged and not supported / weighted flagged.
   Exact fractions, so the bars compare without rounding.
5. **Intervals (95%).** Per stratum, a Dirichlet posterior over the cells (label x flag) that
   stratum can hold for that check (the flag values present in the stratum's population; the
   label `unsure` too where unsure answers were drawn in it, so they keep their share of the
   stratum as in the point estimate), with a Jeffreys prior of 1/2 per cell; 20,000 draws,
   seeded; each draw's cell shares are scaled by N_h and the three ratios computed (unsure
   cells left out; a stratum whose drawn answers are all unsure keeps only the prior in its
   other cells, while the point estimate gives it no weight); the 2.5th and 97.5th
   percentiles, compared with the bars unrounded. (A cell
   with no sampled answer still has prior weight, so a stratum with no miss seen doesn't give
   an interval of zero width.)
6. **The reading** (the primary arm decides):
   - fewer than 8 sampled answers labelled not supported, or fewer than 8 supported: **"too
     few to read"**;
   - otherwise, on the point estimates: recall at least 11/15 and false-alarm rate at most
     1/10: **"fit as a screen"**; recall at least 11/15, false-alarm rate above 1/10:
     **"catches, but flags too many supported answers"**; recall below 11/15, false-alarm rate
     at most 1/10: **"misses"**; both: **"misses, and flags too many supported answers"**;
   - when the 95% interval of recall or of the false-alarm rate reaches the other side of its
     bar (for a pass, its lower end below 11/15 or its upper end above 1/10; for a fail, the
     other way), the reading adds **"(not settled at this size: the 95% interval for ...
     crosses the bar)"**;
   - **unsure answers:** the verdict is computed again with every unsure answer counted as not
     supported, and again counted as supported; if either differs from the primary's verdict,
     the reading adds **"; depends on the N unsure answer(s)"**. Both are reported.
7. **Secondary, not deciding:** S24o's check, the same estimates, intervals and reading
   (labelled secondary); each check's flagged answers in the sample marked not supported (k of
   n, unweighted); a citation-by-citation table of (check verdict, person's mark) over the 104
   real citations and Cohen's kappa on the citations where the check said supported or not
   supported and the person marked supported or not supported (unweighted, descriptive).
8. **Descriptive:** answer labels per stratum; the code-made catch set in the sample by label;
   the fully correct answers in the sample by label and flag; **Claude's post hoc reading
   against the person**, for each of the 12 post hoc answers (and none else: the reading
   covers only these 40): "real error" and "miss" agree with `not supported`, "false alarm"
   with `supported`, "borderline" with neither (counted as k of n, unsure marks left out);
   every note.
9. **Output:** `docs/results/flag-labels-s24u/result.json`, with the sheet's SHA-256, the commit
   that added it and HEAD. The README then reports the registered reading, and the prereg
   index row moves from "registered, waiting for the owner" to the result.

## 4. Power, computed now

`uv run python scripts/flag_labels.py power`: 2,000 simulated labellings per row, each
stratum's flags as in the population; a person calls a share pf of the flagged answers and
pu of the others not supported, alike in every stratum; no unsure answers; point estimates
only (the settledness suffix isn't simulated). "True" is the population value under that
scenario.

| pf, pu | true recall, false alarms | fit | catches, flags too many | misses | misses, flags too many |
|---|---|---|---|---|---|
| 0.60, 0.03 | 0.94, 0.24 | 0.006 | 0.992 | 0 | 0.001 |
| 0.60, 0.10 | 0.82, 0.25 | 0.004 | 0.849 | 0 | 0.147 |
| 0.60, 0.20 | 0.69, 0.27 | 0.002 | 0.329 | 0.002 | 0.668 |
| 0.75, 0.03 | 0.95, 0.16 | 0.122 | 0.877 | 0 | 0 |
| 0.75, 0.10 | 0.85, 0.17 | 0.111 | 0.853 | 0 | 0.037 |
| 0.75, 0.20 | 0.74, 0.19 | 0.062 | 0.469 | 0.017 | 0.451 |
| 0.90, 0.03 | 0.96, 0.07 | 0.784 | 0.215 | 0 | 0 |
| 0.90, 0.10 | 0.87, 0.08 | 0.721 | 0.267 | 0.003 | 0.009 |
| 0.90, 0.20 | 0.77, 0.09 | 0.517 | 0.218 | 0.128 | 0.137 |
| 0.95, 0.03 | 0.96, 0.04 | 0.959 | 0.041 | 0 | 0 |
| 0.95, 0.10 | 0.88, 0.04 | 0.951 | 0.045 | 0.004 | 0.001 |
| 0.95, 0.20 | 0.78, 0.04 | 0.735 | 0.053 | 0.176 | 0.035 |

("too few to read" happened in at most 0.1% of runs.) **What this can and can't tell
apart.** When the flags are mostly right (pf 0.95) or often wrong (pf 0.6) and pu is at most
0.1, the verdict comes out as the truth would have it 85 to 99% of the time; at pu 0.2, 67 to
74%. Near the bar (pf 0.9, a true false-alarm rate of 0.07 to 0.09) about one labelling in
four lands on the wrong side at pu up to 0.1, and about one in two at pu 0.2: with 23 flagged
answers drawn (14, and 9 of the 12 post hoc ones), the false-alarm rate is not measured more
finely than that, and the settledness suffix is there to say so. Recall rests on the misses
among the 34 not-flagged answers drawn; at pu 0.2 the "misses" readings become common.

## 5. Expectation, written now

Guesses, with numbers, so they can be wrong. In the flagged stratum (no "fully correct"
answer; 39 of 93 in the code-made catch set, which S24p's and S24s's post hoc readings found
to be almost all real wrong-point citations) I expect about 75 to 85% marked not supported;
in the post hoc stratum, Claude's reading (16 real errors, 11 false alarms, 5 borderline on
the flagged ones, the 5 misses) suggests about 55 to 65%; in the not-flagged stratum (155 of
162 "fully correct") about 3 to 10%. Overall pf about 0.72 and pu about 0.06: true recall about
0.9 and a false-alarm rate about 0.15 to 0.2, so **"catches, but flags too many supported
answers"** (about 70%), "fit as a screen" about 15%, a "misses" reading about 10%, and the
false-alarm half "not settled" about half the time. Precision about 0.7 (0.6 to 0.8). S24o's
check (secondary): about the same, a little lower recall. Citation kappa about 0.5 to 0.7.
Claude's post hoc reading agreeing on about 75% of the scored answers. Unsure on 5 to 15% of
the citations, rarely changing the verdict. All 6 controls marked not supported.

**How I'll read it.** "Fit as a screen" against a person would put back S24o's recommendation
(an opt-in screen for a person to read, never a score) on answers like these, with the person's
own definition of a false alarm in place of the code's. "Catches, but flags too many supported
answers" says what S24s said, now with a person's labels: the screen finds most unsupported
citations at the cost of reading about one supported answer in K flagged; whether that cost is
worth paying is a judgement, which the README will state as such. A "misses" reading would
withdraw the catch half of every earlier verdict: the code-made catch sets were easier than
what a person finds. "Invalid check" means these labels are not used; a repeat would need its
own registration.

## 6. What this can't do

The answers and the checks' verdicts exist and were published; Claude has read some of them
(the post hoc stratum, and the S24s write-up). Only the labels are new, and they are made blind
to the verdicts. Anything read into the notes afterwards is post hoc and labelled as such.

## 7. Limits

One person, one pass, no second rater, so no agreement figure between people; he is not a
lawyer; he applies the check's own definition, so agreement says whether the check does what
it says, not whether the answers are good law. He knows the series' hypothesis and may
recognise answers quoted in the README. The sample is small (60 answers, 104 citations); the
answers are from four 3.8 to 8B generators on one question set with gold annotations by
Claude; one judge (qwen2.5:14b-8k), one server build. The page shows the person what S24s's
variant showed its judge (all cited clauses of the answer, and the clauses a cited one refers
to), more than S24o's check showed its judge, so the secondary comparison is against a person
who saw more. The controls measure attention to a gross mismatch, not to a subtle one, and
anyone who reads the public code can find them; they guard against a hasty pass, not against
a labeller who looks them up. The number of cited clauses on an answer's screen goes with its
stratum (29 of the 34 not-flagged answers drawn cite one clause, 1 of the 14 flagged), which
the page can't hide. The estimator is a combined ratio over the strata (consistent, with a
small bias at this size); it doesn't use the known number of flagged answers inside a stratum
(post-stratifying on it would change the false-alarm estimate by about 0.01 by a reviewer's
simulation), and the intervals have no finite-population correction (12 of 40 and 34 of 162
are drawn), so they are a little wide. Nothing in git stops a force-push that rewrites the
sheet's commit; GitHub's push history and the commit the result records are the witnesses,
and the README will quote that commit. The law's text is the repository's transcription with its six
corrections, which the owner has not yet checked against the official PDF (a separate Needs
Ahmad item).

**Before this file was pushed**, two fresh Claude (Opus) reviewers read the code, the page,
the tests and a draft of this file; neither found anything high in the code. Review A (code
and statistics) found 3 medium: the code was frozen only from the sheet's commit, not from the
registration (now from the first commit that adds this file); the intervals dropped unsure
answers from their stratum while the point estimate kept them (now an unsure cell); the power
paragraph overstated the table (rewritten); and lows: interval ends rounded before the bars
were compared (now unrounded), the template not pinned (its hash is in the key and it is in
the frozen code), the estimator's choices and a force-push unstated (now in the limits), and
five mutations of the reading code that no test caught (tests added; each now fails one).
Review B (the page and this file) found 1 high: the draft listed the six planted clauses by
topic in a file the labeller is sent to (removed; the labeller is told to read only the how-to section, now section 0 at the top);
4 medium: five controls shared a question with a sampled answer and one carried a link hinting
at the original article (both now excluded, the controls drawn again), the same code-freeze
gap, the same power sentence, and folding open a clause's referenced clauses took the keys
away (fixed); and lows: the time estimate (now 90 to 120 minutes, about 10,700 words), gaps in
the "don't open" list (the git history, the rest of this file), the page's wording about the
planted citations and their pass mark (reworded, the pass mark left off the page), a fragile
commit step (now `git commit -- <sheet>`), the clause count that goes with the stratum (in
the limits), and Enter leaving a note (now only Esc does).

A third fresh Opus reviewer read those fixes and this file. It found nothing high and 2
medium: the code freeze didn't check that the registration came before the sheet (now
`analyse` refuses unless the prereg's first commit is an ancestor of the sheet's), and the
how-to section sat at the end, so reaching it meant scrolling past the rest (now section 0 at
the top, with a stop line; `docs/preregistrations.md` and the README's What's next, which give
the strata's sizes, joined the "don't open" list); and lows, all taken: a draw with fewer than
6 eligible controls now stops instead of drawing fewer, more tests (the anchor is the first
commit that adds this file, an interval end within rounding of a bar, the template in the
frozen code), a sentence on a stratum whose drawn answers are all unsure, a keyboard user's
focus on a folded block, and this file's wording about what the page test checks.
