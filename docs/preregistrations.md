# Pre-registered tests

Every pre-registered measurement in this repository, on one page, with the nulls and the
wrong expectations left in. The details are in the sections of [`studies.md`](studies.md) and
[`citation-check.md`](citation-check.md) linked from each row, which were README sections until
2026-12-25: "the README" below means that text. This page adds nothing new and recomputes nothing.

**How to read this.** "Pre-registered" here means that the question, the primary measure, the
test and the rule that turns the result into a verdict were committed before the data they
judge existed or was scored: for S22 to S24h as the table script that applies the rule
(`scripts/*_table.py`, `scripts/bm25_weight.py`; S22's while its answers were still being generated, before any were scored), from S24i on as a `docs/prereg-*.md` file.
S24i and S24j score saved answers again with a new reading of the citation check: for those,
what has to come after the registration is the scoring, not the answers, and the README says
the answers they change had been read first. The order was checked from git, not taken from
the text: for each test, the commit that registered it against the first commit holding the
results it registers (git committer times, from this PC's clock), and when each was on GitHub:
the earlier of the first GitHub Actions run whose head contains the commit and the first push
event that contains it (GitHub's clock; the events API misses some pushes, so this is an upper
bound on the push). The PC's clock ran about 77 to 85 s behind GitHub's on 2026-12-14/15 (the
README's own checks against api.github.com), so gaps under 5 minutes are called **too close to
call from timestamps**. A commit time is only an upper bound on when results were seen: they
were made a few minutes before they were committed. Where the README records when the first
model run or retrieval started, that is quoted, by the PC's clock. The 40 held-out questions,
the prompt wordings and their Indonesian versions, and the readings of the answers were
written by Claude (an AI), not by a person or a lawyer, as the README says; no native speaker
has checked the Indonesian. The numbers are copied from the README and the files in
[`results/`](results/).

Session ids (S22, S24b ...) are the build log's; the README uses them too.

## The tests

Dates are the registration commit's (UTC+7). "The 60" are the golden questions, "the 40" the
held-out ones. "Order" is explained in the last section.

| # | Date | Question | Registered | Results first committed | Primary outcome as registered | Result | Registered verdict | Order |
|---|---|---|---|---|---|---|---|---|
| S22 | 2026-12-10 | [Which of the 18 chunking × retriever × reranker cells should be the pick?](studies.md#the-experiment-matrix) | [`scripts/generation_table.py`](../scripts/generation_table.py), [`2e204c1`](https://github.com/Julminus/pdp-rag-eval/commit/2e204c1), committed while the answers were being generated, before any cell's scores were printed | [`6fe651f`](https://github.com/Julminus/pdp-rag-eval/commit/6fe651f) (13 cells); the last five in [`861b20c`](https://github.com/Julminus/pdp-rag-eval/commit/861b20c) | Qualify: at least 9 of 10 unanswerable refused and faithfulness ≥ 4.5; rank by valid gold citation on the 60; prefer fewer context words when an exact McNemar test can't tell two cells apart | All 18 qualify. Pick: clause chunks, dense, reranker on: 0.75 of the 60, 339 words of context. Against plain clause/dense: 45 against 44 (5 / 4, p = 1.0) | "The rule's pick: clause chunks, dense retrieval, reranker on." The last five cells "didn't change the pick" | shown |
| S24b-1 | 2026-12-11 | [Does one prompt sentence asking the model to compare the excerpts first (`--compare`) give more valid gold citations?](studies.md#two-fixes-for-the-wrong-point-citations-measured) | [`scripts/variants_table.py`](../scripts/variants_table.py), [`646b625`](https://github.com/Julminus/pdp-rag-eval/commit/646b625) | [`682281c`](https://github.com/Julminus/pdp-rag-eval/commit/682281c) | Valid gold citation on the 60 against the baseline, exact McNemar; "better" only if p < 0.05 with more right only in the variant, 9 of 10 unanswerable refused and faithfulness ≥ 4.5 | 41 of 60 against 44; 1 / 4, p = 0.375; unanswerable 10/10; faithfulness 4.88 | "no detectable difference" | commit order only: pushed with its results |
| S24b-2 | 2026-12-11 | [Does showing each retrieved clause with the rest of its article (`--neighbours`) give more valid gold citations?](studies.md#two-fixes-for-the-wrong-point-citations-measured) | the same rule, [`646b625`](https://github.com/Julminus/pdp-rag-eval/commit/646b625) | [`682281c`](https://github.com/Julminus/pdp-rag-eval/commit/682281c) | As S24b-1 | 49 of 60 against 44; 6 / 1, p = 0.125; unanswerable 10/10; faithfulness 4.81 | "no detectable difference" | commit order only: pushed with its results |
| S24d | 2026-12-12 | [Does a prompt asking for full sentences (`--sentences`) give more full answers?](studies.md#a-prompt-that-asks-for-full-sentences-measured) | [`scripts/sentences_table.py`](../scripts/sentences_table.py), [`310a8d9`](https://github.com/Julminus/pdp-rag-eval/commit/310a8d9) | [`7983520`](https://github.com/Julminus/pdp-rag-eval/commit/7983520) | Full answers on the 60 against the default re-run in the same session, exact McNemar; guard: no loss of valid gold citation at p < 0.05; 9 of 10 unanswerable refused; faithfulness ≥ 4.5 | Full answers 56 of 60 against 48, 8 / 0, p = 0.008; valid gold citation 39 against 44, 2 / 7, p = 0.180; unanswerable 10/10; faithfulness 4.81 | "By the rule it passes ("better")". The default stays, as the rule said it would whatever the verdict | shown |
| S24f-A | 2026-12-13 | [Does `--neighbours` repeat its gain on 40 new questions, with the reranker?](studies.md#both-on-40-new-questions-measured) | [`scripts/heldout_table.py`](../scripts/heldout_table.py) with the 40 questions, [`132480f`](https://github.com/Julminus/pdp-rag-eval/commit/132480f) | [`27130dd`](https://github.com/Julminus/pdp-rag-eval/commit/27130dd) | Valid gold citation on the 40 against the default, exact McNemar, at 0.05; floors as before | 30 of 40 against 29; 3 / 2, p = 1.0 | "no detectable difference" | shown |
| S24f-B | 2026-12-13 | [Does `--cited-sentences` (full sentences, each with its bracketed citation) give more full answers on the 40?](studies.md#both-on-40-new-questions-measured) | the same rule, [`132480f`](https://github.com/Julminus/pdp-rag-eval/commit/132480f) | [`27130dd`](https://github.com/Julminus/pdp-rag-eval/commit/27130dd) | Full answers on the 40 against the default, exact McNemar, at 0.05; guards: no loss of valid gold citation at p < 0.05, at most 2 more answers without a bracketed citation | Full answers 36 of 40 against 32, 4 / 0, p = 0.125; valid gold citation 31 against 29, 3 / 1, p = 0.625; without a bracketed citation 1 and 1 | "no detectable difference" | shown |
| S24h | 2026-12-14 | [Does a BM25 weight in the hybrid, chosen on the 60, beat dense retrieval on the 40?](studies.md#a-bm25-weight-chosen-on-the-60-and-tested-on-the-40) | [`scripts/bm25_weight.py`](../scripts/bm25_weight.py), [`51c9398`](https://github.com/Julminus/pdp-rag-eval/commit/51c9398) | [`7fc0ab7`](https://github.com/Julminus/pdp-rag-eval/commit/7fc0ab7) (the choice on the 60); [`cc09c8a`](https://github.com/Julminus/pdp-rag-eval/commit/cc09c8a) (the 40) | The weight with the best hit@3 on the 60 (ties to the lower), per setting; on the 40, exact McNemar on hit@3 against dense; an answer-level test only if a weight above 0 beats dense at p < 0.0125 | The 60 chose weight 0 (dense) in every setup, so no test against dense. Against the plain hybrid (decides nothing): 33 against 22 without the reranker (12 / 1, p = 0.0034), 34 against 32 with it (3 / 1, p = 0.625) | "The choice: weight 0, which is dense, in every setup"; no test against dense on the 40, and no answer-level test | too close to call |
| S24i | 2026-12-14 | [Should `[Pasal N]` (2 ≤ N ≤ 11) be read as Pasal 1 when Pasal 1 was shown and Pasal N wasn't?](studies.md#pasal-1-cited-by-its-definition-number-read-as-pasal-1) Saved answers, no model run | [prereg](prereg-s24i-definition-citations.md), [`a8291d9`](https://github.com/Julminus/pdp-rag-eval/commit/a8291d9) | [`4a33440`](https://github.com/Julminus/pdp-rag-eval/commit/4a33440) | Valid gold citation per run, rule on against off, exact McNemar | 11 of the 1,760 saved answers meet the rule, on 4 questions; all 11 become valid gold citations, none lost: 1 against 0 in each of 11 runs, p = 1.0 | "as registered, no run shows a detectable difference; the result is the count" | too close to call |
| S24j | 2026-12-14 | [Should `[Pasal 1 ayat N]` be read as Pasal 1 when definition N was shown?](studies.md#pasal-1-cited-with-its-definition-number-as-a-clause-read-as-pasal-1) Saved answers, no model run | [prereg](prereg-s24j-definition-clauses.md), [`93078b1`](https://github.com/Julminus/pdp-rag-eval/commit/93078b1) | [`1c65b45`](https://github.com/Julminus/pdp-rag-eval/commit/1c65b45) | As S24i | 34 answers change, in 19 of the 26 runs, all to a valid gold citation, none lost; no run gains more than 3 (3 against 0 is p = 0.25); the held-out runs have none | "as registered, no run shows a detectable difference" | too close to call |
| S24k | 2026-12-14 | [Does a prompt sentence asking for `[Pasal 1]` on a definition (`--cite-pasal-1`) give more valid gold citations on the definition questions?](studies.md#a-prompt-that-asks-for-pasal-1-on-a-definition-measured) | [prereg](prereg-s24k-pasal-1-prompt.md), [`e8b8d75`](https://github.com/Julminus/pdp-rag-eval/commit/e8b8d75) | [`5018bb2`](https://github.com/Julminus/pdp-rag-eval/commit/5018bb2) | Valid gold citation, as recorded, on the 8 questions whose gold includes Pasal 1, the 60 and the 40 pooled, against the default re-run, exact McNemar; guard: the same on the other 92; floors per set | On the 8: 2 gained, none lost, p = 0.5. Guard: 2 / 3, p = 1.0. No floor missed. The 60: 43 of 60 against 44; the 40: 31 of 40 against 29 | "no detectable difference" | shown |
| S24l | 2026-12-15 | [Does a sentence that calibrates refusal (`--calibrate-refusal`) cut false refusals more than a placebo sentence of the same length?](studies.md#a-prompt-that-calibrates-refusal-against-a-control-sentence-measured) | [prereg](prereg-s24l-refusal-prompt.md), [`602c70e`](https://github.com/Julminus/pdp-rag-eval/commit/602c70e) | [`fc0707f`](https://github.com/Julminus/pdp-rag-eval/commit/fc0707f) | Refusal on the 87 answerable questions whose gold clause was shown, calibrate against control, exact McNemar, both sets pooled; guards: valid gold citation on all 100, at most 2 more of the 13 without their gold clause answered, floors per set | Both arms refused the same 3 (en-22, ho-id-16, ho-id-18): no discordant pair, p = 1.0. Valid gold citation 78 against 75 (5 / 2, p = 0.45); calibrate answered 2 more of the 13; no floor missed | "no detectable difference" | shown |
| S24m | 2026-12-15 | [Does a BM25 weight below 0.25, or any weight on 512-word windows, chosen on the 60, beat dense on the 40?](studies.md#bm25-weights-below-025-and-on-512-word-windows) | [prereg](prereg-s24m-bm25-low-weight.md), [`0defe0b`](https://github.com/Julminus/pdp-rag-eval/commit/0defe0b) | [`2abd62f`](https://github.com/Julminus/pdp-rag-eval/commit/2abd62f) (the choice on the 60); [`8ca24f0`](https://github.com/Julminus/pdp-rag-eval/commit/8ca24f0) (the 40) | Best hit@3 on the 60 per cell (ties to the lower weight; Indonesian alone as a secondary); the chosen weight against dense on the 40 (Indonesian: on its 20), exact McNemar, each test at p < 0.00625 | Chosen: clauses 0.1 (Indonesian 0.02), 512-word windows 0.75 (Indonesian 0.5) without the reranker; 0 with it (no test). On the 40: clauses 33 and 33 (2 / 2, p = 1.0); windows 36 and 36 (2 / 2, p = 1.0); the Indonesian weights find the same questions as dense | "Registered decision: no answer-level test." None of the four tests that ran has a single question more on one side | shown |
| S24o | 2026-12-16 | [Does a judge's check of what an answer says catch the known real-clause-for-the-wrong-point citations, and how often does it flag answers the code checks call fully correct?](citation-check.md#a-check-of-what-an-answer-says-measured) Saved answers, a judge model | [prereg](prereg-s24o-citation-support.md), [`030a224`](https://github.com/Julminus/pdp-rag-eval/commit/030a224) (the code in [`1b6b056`](https://github.com/Julminus/pdp-rag-eval/commit/1b6b056); pre-run corrections [`f5f8011`](https://github.com/Julminus/pdp-rag-eval/commit/f5f8011), [`1f4220e`](https://github.com/Julminus/pdp-rag-eval/commit/1f4220e)) | [`98551ff`](https://github.com/Julminus/pdp-rag-eval/commit/98551ff) (the answers; the attempt's start line in [`e3314cb`](https://github.com/Julminus/pdp-rag-eval/commit/e3314cb), the summary in [`ec2835b`](https://github.com/Julminus/pdp-rag-eval/commit/ec2835b)) | Of 15 catch-set answers, those with a registered wrong citation judged not supported; of 172 fully correct answers, the share flagged; "fit as a screen" at 11 or more caught and at most 10% flagged, "misses" at 7 or fewer | Caught 11 of 15 (*sentence* 5 of 6, *question* 6 of 9); flagged 15 of 172 (0.087), on 10 of 75 questions; 252 requests, 0 errors; one attempt, `watchdog: none` | "fit as a screen" (on the threshold: one catch fewer would have been "partial"). Its rule recommended it as an opt-in screen for a person, not a score; the default pipeline doesn't change. Did not replicate on new answers (S24p), so no longer recommended | shown |
| S24p | 2026-12-17 | [Does S24o's check, unchanged, still pass on new answers nobody had read, with a catch set made by code from the gold annotations?](citation-check.md#the-same-check-on-answers-nobody-had-read-measured) New answers from three generators, the S24o judge | [prereg](prereg-s24p-new-answers.md), part 1 [`40e26d9`](https://github.com/Julminus/pdp-rag-eval/commit/40e26d9) before the answers existed (the code in [`29ab8b1`](https://github.com/Julminus/pdp-rag-eval/commit/29ab8b1), [`769213c`](https://github.com/Julminus/pdp-rag-eval/commit/769213c)); part 2, counts and prompt hash, [`981fbf2`](https://github.com/Julminus/pdp-rag-eval/commit/981fbf2) after the unread answers ([`05bfabe`](https://github.com/Julminus/pdp-rag-eval/commit/05bfabe)) | [`233b5a5`](https://github.com/Julminus/pdp-rag-eval/commit/233b5a5) (the judged answers; the start line in [`2f2eb46`](https://github.com/Julminus/pdp-rag-eval/commit/2f2eb46), the summary in [`86599e3`](https://github.com/Julminus/pdp-rag-eval/commit/86599e3)) | Of the code-made catch set (answers citing real clauses but no gold article, or any on an unanswerable question), those with a wrong citation judged not supported; of the fully correct answers, the share flagged; S24o's thresholds as shares (11/15, 7/15, 10%); "too few to tell" under 10 or 40 | Caught 14 of 23 (0.61; 17 needed), on 11 of 15 questions; flagged 12 of 178 (0.067); 259 requests, 0 errors; one attempt, `watchdog: none` | "partial": S24o's "fit as a screen" did not replicate; the check is no longer recommended as a screen without a new test | shown |
| S24q | 2026-12-17 | [With gemma3:12b as the judge in place of qwen2.5:14b-8k, and nothing else changed, does S24p's check meet S24p's rule?](citation-check.md#the-same-check-with-another-judge-measured) S24p's answers, the judge changed; the answers and S24p's verdicts already read | [prereg](prereg-s24q-gemma-judge.md), [`87792b2`](https://github.com/Julminus/pdp-rag-eval/commit/87792b2) (the code in [`f8daff9`](https://github.com/Julminus/pdp-rag-eval/commit/f8daff9), [`f10c987`](https://github.com/Julminus/pdp-rag-eval/commit/f10c987)) | [`21ea1ff`](https://github.com/Julminus/pdp-rag-eval/commit/21ea1ff) (the judged answers; the start line in [`1554d24`](https://github.com/Julminus/pdp-rag-eval/commit/1554d24), the summary in [`16820a3`](https://github.com/Julminus/pdp-rag-eval/commit/16820a3)) | Of S24p's 23 catch-set answers, those with a wrong citation judged not supported; of its 178 fully correct answers, the share flagged; "fit as a screen" at 17 or more caught and at most 17 flagged, "misses" at 10 or fewer; secondary: the same rule without gemma3:12b's own answers (13 and 100) | Caught 6 of 23 (0.26), on 4 of 15 questions; flagged 2 of 178 (0.011); 259 requests, 0 errors; without gemma3:12b's answers 5 of 13 and 1 of 100; against S24p's judge on the same answers 6 caught by both, 0 by gemma3:12b only, 8 by qwen only (p = 0.008); one attempt, `watchdog: none` | "misses" (secondary also "misses"): at this size (23 answers), changing the judge to gemma3:12b doesn't close S24p's gap, and the next suspect is the check itself; the expectation ("fit" likeliest) was wrong | shown |
| S24r | 2026-12-17 | [With a revised judge question (is the cited clause about what the question asks, then does it support the statement?), developed on S24p's answers, does the check meet S24p's bar on fresh answers nobody had read?](citation-check.md#a-revised-question-for-the-check-tested-on-fresh-answers) Fresh answers from llama3.2:3b, qwen2.5:3b, gemma3:4b; the prompt chosen from three versions on S24p's answers (in sample) before they existed | [prereg](prereg-s24r-revised-question.md), [`b3115c7`](https://github.com/Julminus/pdp-rag-eval/commit/b3115c7) (part 1: the frozen prompt, the generators, the rule; the code and the dev runs in [`3a57b16`](https://github.com/Julminus/pdp-rag-eval/commit/3a57b16)), [`d29bb9c`](https://github.com/Julminus/pdp-rag-eval/commit/d29bb9c) (part 2: counts and both prompt hashes) | [`3415b80`](https://github.com/Julminus/pdp-rag-eval/commit/3415b80) (the judged answers; the fresh answers, unread, in [`ad6f7d6`](https://github.com/Julminus/pdp-rag-eval/commit/ad6f7d6); the start line in [`b43acd8`](https://github.com/Julminus/pdp-rag-eval/commit/b43acd8); the original-question arm in [`9458fb8`](https://github.com/Julminus/pdp-rag-eval/commit/9458fb8); the summaries in [`0adf9bc`](https://github.com/Julminus/pdp-rag-eval/commit/0adf9bc), [`cabb6b9`](https://github.com/Julminus/pdp-rag-eval/commit/cabb6b9)) | Of the 22 catch-set answers (code-made, as S24p), those with a wrong citation judged not supported; of the 113 fully correct answers, the share flagged; "fit as a screen" at 17/23 of the catch set or more (17 of 22) and at most 10% flagged (11 of 113), "misses" at 10/23 or less (9 of 22); secondary: S24o's question on the same answers, paired (descriptive) | Caught 17 of 22 (0.77), on 13 of 16 questions; flagged 13 of 113 (0.115); 180 requests, 0 errors; S24o's question: 16 of 22, 12 of 113 ("partial"); paired: catches 15 both, 2 revised only, 1 original only (p = 1.0), flags 9 both, 4 and 3 (p = 1.0); dev set (in sample) 17 of 23, 14 of 178; one attempt per arm, `watchdog: none` | "catches, but flags too many correct answers": the catch half met the bar, the flag half missed it by two; no measurable difference from S24o's question; neither recommended as a screen; the expectation ("partial" a little likelier than "fit", flags 5 to 10%, S24o's question catching about 0.45 to 0.65) was wrong on the flags and on S24o's question, and the verdict was the outcome given 10% | shown |
| S24s | 2026-12-17 | [With S24o's question unchanged, but the judge also shown the answer's other cited clauses and the clauses a cited clause refers to, developed on S24p's and S24r's answers, does the check meet S24r's bar on fresh answers nobody had read?](citation-check.md#more-shown-to-the-judge-tested-on-fresh-answers) Fresh answers from mistral:7b, aya-expanse:8b, granite3.3:8b, phi4-mini:3.8b, pulled for the test; one version, frozen by a rule written before its development run (in sample) | [prereg](prereg-s24s-what-the-judge-is-shown.md), [`4c7d5a2`](https://github.com/Julminus/pdp-rag-eval/commit/4c7d5a2) (part 1: the frozen variant, the generators, the rule; the code and the dev run in [`adc99e3`](https://github.com/Julminus/pdp-rag-eval/commit/adc99e3)), [`0615cba`](https://github.com/Julminus/pdp-rag-eval/commit/0615cba) (part 2: counts and both prompt hashes) | [`39f93cc`](https://github.com/Julminus/pdp-rag-eval/commit/39f93cc) (the judged answers; the fresh answers, unread, in [`44e5233`](https://github.com/Julminus/pdp-rag-eval/commit/44e5233); the start line in [`8e7828c`](https://github.com/Julminus/pdp-rag-eval/commit/8e7828c); S24o's check's arm in [`6d90463`](https://github.com/Julminus/pdp-rag-eval/commit/6d90463); the summaries in [`e157845`](https://github.com/Julminus/pdp-rag-eval/commit/e157845), [`ee4d6bb`](https://github.com/Julminus/pdp-rag-eval/commit/ee4d6bb)) | Of the 45 catch-set answers (code-made, as S24p), those with a wrong citation judged not supported; of the 190 fully correct answers, the share flagged; "fit as a screen" at 17/23 of the catch set or more (34 of 45) and at most 10% flagged (19 of 190), "misses" at 10/23 or less (19 of 45); secondary: S24o's check on the same answers, paired (descriptive) | Caught 41 of 45 (0.91), on 21 of 22 questions; flagged 32 of 190 (0.168); 512 requests, 0 errors; S24o's check: 41 of 45, 27 of 190 (the same verdict); paired: catches 40 both, 1 and 1 (p = 1.0), flags 24 both, 8 more shown only, 3 S24o's only (p = 0.23); dev set (in sample) 36 of 45, 28 of 291; one attempt per arm, `watchdog: none` | "catches, but flags too many correct answers" for both: the catch half met the bar, the flag half missed it by 13; the two checks can't be told apart; no check recommended as a screen; the expectation (variant 0.65 to 0.8 caught, S24o's 0.6 to 0.75, flags 7 to 12%) was wrong on both, and the verdict was the outcome given 25% | shown |
| S24u | 2026-12-20 | Measured against a person's citation-by-citation labels of a blinded, stratified sample of S24s's judged answers, does S24s's check flag at least 11/15 of the answers the person marks not supported, while flagging at most 10% of those the person marks supported? Saved answers and verdicts, no model run; the labels are the owner's, a native Indonesian speaker | [prereg](prereg-s24u-flag-labels.md), [`35a0451`](https://github.com/Julminus/pdp-rag-eval/commit/35a0451) (the code, the page template and the key in the commits before it) | not yet: the labelling page waits for the owner | Recall and false-alarm rate, each answer weighted by its stratum (60 answers drawn from 295: 12 of the 40 Claude read post hoc, 14 of 93 other flagged, 34 of 162 not flagged; 104 citations), 95% intervals from a Dirichlet posterior; "fit as a screen" at recall at least 11/15 and false alarms at most 1/10, with "not settled" when an interval crosses a bar; valid only if 5 of 6 planted citations are marked not supported; secondary: S24o's check, precision, kappa per citation, Claude's post hoc reading | registered, waiting for the owner | registered, waiting for the owner | not run |

## Notes

Post hoc notes are given only where the README gives them, and labelled as the README labels
them. No `docs/prereg-*.md` file was edited after its results. Three rule scripts were:
`scripts/generation_table.py`, S22's, in `45493be` (2026-12-10 03:11, after the first 13
cells' results and before the last five's: its scoring function moved into the package,
unchanged), `scripts/variants_table.py` in the S24b results commit `682281c` (the p-value printed with 3
decimals instead of 2; no rule changed), and `scripts/bm25_weight.py` in `1433be5` for S24m
(its functions take any chunking and grid; the commit says S24h's selection and summary re-ran
byte-identical). Analysis scripts that print the tables were also changed after their
results: `pasal_1_prompt_table.py` (in the results commit `5018bb2`, the form count split
into exact and read `[Pasal 1]`, then `490d7dd`, `f31806f`), `refusal_prompt_table.py`
(`951b0e4`: rows pooled for S24l's primary limited to answerable ones, the README's registered
numbers as reported; `9ed6c77`: whole-reply refusals normalised) and `bm25_low_weight.py` (`7551ca9`, an added check that
weight 0 ranks as dense).

- **S22.** "That is the best of 18 on the same questions it was chosen on, so expect less on
  new ones." The project's default departs from the pick (no reranker), "a stated departure
  from the rule's pick" on a one-question difference.
- **S24b.** The README: "the timing of the pre-registration rests on the commit order" (the
  reply cache stays on this PC). Neighbours' 0.82 was the highest count so far; three of its
  six gains and its loss are the form of a reply, not which article it cites. Later, S24j's
  reading turns its 6 against 1 into 5 against 1 (p = 0.22); the verdict stands.
- **S24d.** Counted after reading the answers, not part of the rule: 10 answers without a
  bracketed citation against 1. Two of the eight gains are correct refusals turned into wrong
  answers (en-09, id-03); without them 6 against 0, p = 0.031, and counting only the five
  bare answers it fixed, 5 against 0, p = 0.063, "which would not pass". The README: "this
  wording isn't a candidate yet".
- **S24f.** A first attempt was stopped by the memory watchdog and its replies thrown away
  (rule 3); "while diagnosing, the first four default answers of the stopped attempt were
  read; the rule had already been committed". Two of cited-sentences' four gains are correct
  refusals turned into wrong answers; "counting only the right gains, it is 2 against 0".
- **S24h.** The 40 had been answered once in S24f with clause/dense and the reranker, so that
  setup's top 5 there was known when the rule was written (the rule says so). Exploratory,
  not a test: the 40 would have chosen 0 too.
- **S24i.** "The 11 answers below were found (by reading the saved answers) before the rule
  was written ... so the direction was close to certain". The first version of the code read
  each article of a range on its own, beyond the registered rule; it was corrected after
  review, back to the rule, and the results file came out byte-identical.
- **S24j.** "The 34 answers were counted (in S24i's review) before the rule was written ... so
  the result is a count, not a test." Five of the 34 cite the wrong definition; read strictly
  the gains are 29. The README: git "proves the order of the commits and pushes, not when
  scoring was first run".
- **S24k.** A slip in the prereg's power note (not part of the rule): on the guard's 92
  pairs, 8 against 1 also reaches p < 0.05. Counted after the run: the sentence changed 37 of
  70 answers on the 60 and 18 of 50 on the 40, and there was no control sentence, so 2
  against 0 "can't be credited to what the sentence says". A first attempt was stopped by the
  watchdog and its replies thrown away (the registered rule).
- **S24l.** Checked after the run, not registered: counting only whole-reply refusals, the
  calibrate arm answers 8 of the 13 questions without their gold clause against the control's
  5, which would have met the limit of 3. Both arms answered the same 3 of the default's 6
  false refusals; "the expected verdict was right for the wrong reason".
- **S24m.** "No outcome could have passed, and the prereg missed it": with the correction for
  eight tests a pass needed at least 9 to 0, more than dense missed in any cell. Exploratory:
  the 40 would have chosen 0.05 on clauses and 0.25 on windows.

- **S24o.** Read after the run, knowing the verdicts (post hoc, not part of the rule): 10 of
  the 15 flagged fully correct answers are real errors the code checks pass (on 5 questions),
  4 are false alarms and 1 is borderline (7 of the 10 are wrong or incomplete answers, 3 right
  answers citing the wrong clause). The 15 catch-set answers had been read before the judge
  prompt was written, so the catch count is a development-set number; the 11 catches fall on 9
  questions. Post hoc, and only a hypothesis: id-03, and partly ho-id-15, of the four misses
  are the registration's own limit (a general clause overridden by an exception elsewhere).
- **S24p.** Read by Claude after the run, knowing the verdicts (post hoc, not blind, not part of the rule): all 23
  catch-set answers cite a real clause for the wrong point (one borderline), so the misses are
  the judge's, not gold annotations missing a right answer; 6 of the 9 misses restate a clause
  for a question it isn't about. Of the 12 flagged fully correct answers, 6 are real errors (4
  wrong answers, 2 right conclusions on the wrong clause), 5 false alarms and 1 borderline.
  12 of the 23 catch-set answers are on S24o's 7 questions with a wrong citation, and 11 of
  them cite the same clause S24o's set had marked wrong. No
  reviewer read the registration before it was pushed (unlike S24o's).
- **S24q.** Not blind: the 312 answers, S24p's verdicts and Claude's reading of them were public
  before the registration; only gemma3:12b's verdicts were new, and the judge was chosen after
  S24p failed. Read by Claude after the run, knowing the verdicts (post hoc, not blind, not part
  of the rule): gemma3:12b's reasons on its 17 misses compare what the clause says with what the
  answer says and don't weigh whether the clause is about the question; in three it accepts by
  inference what the clause doesn't say, in two it reads into the clause what it doesn't hold
  (a rule on cameras into Pasal 20 ayat (2), corporations into Pasal 71 ayat (4)), and in at
  least two more it calls a clause support for a claim it doesn't make. One fresh reviewer read the code and a draft of the
  registration before it was pushed.
- **S24r.** The prompt was developed on S24p's answers (read, with S24p's verdicts and Claude's
  reading public): three versions, 17/14, 19/19 and 17/20 caught/flagged of 23/178, every
  verdict in `results/citation-support-s24r-dev/`; the rule for picking one (most catches
  within 17 flags) was written down after the first version's numbers, so v1 was frozen, at
  S24p's bar with no margin, in sample. The test answers are fresh: generated after part 1 was
  pushed and pushed unread. Read by Claude after the runs, knowing the verdicts (post hoc, not
  blind, not part of the rule): of the 5 misses, 4 cite a clause for the wrong point (all 4
  wrong citations an earlier run had also missed, in S24o or S24p) and 1 is borderline; in two the judge described the clause
  as if it were about the question, in two it named different points and still said
  supported. Of the 13 flags, 6 are real errors, 5 false alarms (3 of them a clause faulted
  for not covering a part of the question it wasn't cited for: another clause was cited for
  that part in gemma3:4b's id-22 and en-25, none in ho-en-08) and 2 borderline; a second,
  equally post hoc read would count gemma3:4b's id-22 as borderline (its first sentence puts
  the public under ayat (1)'s 3 × 24 hours).
  No reviewer read the registration before it was pushed.
- **S24s.** The variant was developed on S24p's and S24r's answers (read): one version, 36/28 of
  45/291 caught/flagged, every verdict in `results/citation-support-s24s-dev/`, frozen by a rule
  written down (06:52:30 local) before its only development run; in sample, and 3 of its 6 dev
  catch gains were on answers whose requests carried no new block. The test answers are fresh:
  generated about 5 min 20 s after part 1 was on GitHub (by GitHub's clock, the PC's corrected
  by its measured offset) and pushed unread. Read by Claude after the runs, knowing the verdicts
  (post hoc, not blind, not part of the rule): the 4 misses all cite a clause for the wrong
  point; of the 32 flags, 16 are real errors, 11 false alarms (6 of them a clause faulted for a
  part another, shown, clause covers) and 5 borderline; S24o's check's 27: 14, 9 and 4. No
  reviewer read the registration before it was pushed.

## How the order was checked

For each registration commit: its committer time; when it was on GitHub (the earlier of its
first GitHub Actions run and its first push event, GitHub's clock, UTC); the first commit
holding the results it registers, and when that was on GitHub. **Gap A** = results commit
minus registration commit, both committer times on the PC's clock. **Gap B** = results commit
(committer time, PC clock) minus the registration's time on GitHub (GitHub's clock); the PC's
clock was behind, so the true gap B is about 80 s larger than shown. In every row the
registration commit is an ancestor of the results commit on `main`. Reading: **shown** if both
gaps are at least 300 s; **too close to call** if either is under 300 s but positive;
**commit order only** if the registration reached GitHub in the same push as its results.
Times are UTC+7 for commits, UTC for GitHub.

| Test | Registration commit (committer) | On GitHub by, UTC (push event or first CI run, whichever is earlier; the run id is the first CI run's, created up to 2 s after a push event) | Results commit (committer) | On GitHub by (same) | Gap A | Gap B | Reading |
|---|---|---|---|---|---|---|---|
| S22 | `2e204c1` 2026-12-10 02:02:32 | 2026-12-09 19:04:03 (48381406600) | `6fe651f` 02:42:08 | 19:43:37 (48389291163) | 2,376 s | 2,285 s | shown |
| S24b | `646b625` 2026-12-11 01:32:13 | 18:55:51 (48622056148, whose head is a later commit) | `682281c` 01:48:03 | 18:55:51 (the same run) | 950 s | −468 s | commit order only |
| S24d | `310a8d9` 2026-12-12 22:45:25 | 15:46:56 (48993497773) | `7983520` 22:53:47 | 15:55:16 (48994323918) | 502 s | 411 s | shown |
| S24f | `132480f` 2026-12-13 23:23:24 | 16:24:55 (49133870250) | `27130dd` 23:37:23 | 16:38:55 (49135375614) | 839 s | 748 s | shown |
| S24h, the 60 | `51c9398` 2026-12-14 01:31:59 | 2026-12-13 18:33:29 (49147560206) | `7fc0ab7` 01:35:47 | 18:37:16 (49147955376) | 228 s | 138 s | too close to call |
| S24h, the 40 | `51c9398` | as above | `cc09c8a` 01:37:39 | 18:39:07 (49148145238) | 340 s | 250 s | too close to call |
| S24i | `a8291d9` 2026-12-14 11:27:03 | 04:28:32 (49212548257) | `4a33440` 11:31:26 | 04:40:15 (49213918239) | 263 s | 174 s | too close to call |
| S24j | `93078b1` 2026-12-14 11:51:19 | 04:52:47 (49215346334) | `1c65b45` 11:53:23 | 05:01:12 (49216317809) | 124 s | 36 s | too close to call |
| S24k | `e8b8d75` 2026-12-14 21:45:27 | 14:46:55 (49313147070) | `5018bb2` 22:01:19 | 15:02:50 (49316507850) | 952 s | 864 s | shown |
| S24l | `602c70e` 2026-12-15 00:33:00 | 2026-12-14 17:34:29 (49349388904) | `fc0707f` 00:54:07 | 17:57:41 (49354190001) | 1,267 s | 1,178 s | shown |
| S24m, the 60 | `0defe0b` 2026-12-15 02:08:52 | 2026-12-14 19:10:22 (49369206072) | `2abd62f` 02:18:54 | 19:20:25 (49371304936) | 602 s | 512 s | shown |
| S24m, the 40 | `0defe0b` | as above | `8ca24f0` 02:24:16 | 19:25:47 (49372411738) | 924 s | 834 s | shown |
| S24o | `030a224` 2026-12-16 03:44:07 | 2026-12-15 20:45:38 (49643308968) | `98551ff` 07:30:59 | 00:32:30 (49684346270) | 13,612 s | 13,521 s | shown |
| S24p | `40e26d9` 2026-12-17 02:03:41 | 2026-12-16 19:05:23 (49879940801) | `233b5a5` 02:15:49 | 19:17:32 (49882493515, cancelled by the next push) | 728 s | 626 s | shown |
| S24q | `87792b2` 2026-12-17 02:52:56 | 2026-12-16 19:54:40 (49890235979) | `21ea1ff` 03:03:30 | 20:05:13 (49892449654, cancelled by the next push) | 634 s | 530 s | shown |
| S24r | `b3115c7` 2026-12-17 03:36:29 | 2026-12-16 20:38:12 (push event; CI run 49899265284 at 20:38:13) | `3415b80` 03:45:25 | 20:47:08 (49901042144) | 536 s | 433 s | shown |
| S24s | `4c7d5a2` 2026-12-17 07:03:10 | 2026-12-17 00:04:51 (push, activity API; CI run 49937812552 at 00:04:54) | `39f93cc` 07:25:44 | 00:27:24 (push, activity API; CI run 49941464610 at 00:27:26, cancelled by the next push) | 1,354 s | 1,253 s | shown |

**Where the order can't be shown from timestamps.**

- **S24b** (both variants) was registered in a local commit 15 min 50 s before its results
  commit, by the PC's clock, but the two reached GitHub in the same push (first CI run
  48622056148, created 2026-12-10 18:55:51Z, holds both). So only the local commit order
  shows the rule came first; GitHub doesn't. The README says as much.
- **S24h** was committed 3 min 48 s before its choice on the 60 and 5 min 40 s before its
  results on the 40, and GitHub had it 2 min 18 s and 4 min 10 s (by mixed clocks) before
  those commits: too close to call. The README records no run start time for it.
- **S24i** and **S24j** were committed 4 min 23 s and 2 min 4 s before their results. Both
  score saved answers, and the README says the answers they change had been read and counted
  before each rule was written, so for these two the registration fixes the reading, not
  blindness to the data; the README calls each result "the count".

For the others the README adds the start of the first model run or retrieval, by the PC's
clock: S24k's first model load at 21:48:45 (about 14:50:02Z, after the registration's CI run
at 14:46:58Z), S24l's at 00:38:07 (about 17:39:32Z, after its push at 17:34:29Z and CI run at 17:34:31Z), and S24m's first run at
02:12:39 (about 19:14:01Z, after 19:10:22Z), with its choice on the 60 on GitHub (19:20:25Z)
before the first run on the 40 (02:19:08, about 19:20:30Z). That last gap is about 5 s by mixed
clocks, too close to call on its own; the choice was committed 602 s after the registration. S24o's run pushed its own start line (`e3314cb`, 00:27:10 by the PC's clock in UTC; CI run
49683722996 created 00:28:41Z) before its first judge request; the judge's model load is at
07:27:14 local, hours after the last pre-run correction was on GitHub (21:00:50Z). S24p's
rule is in its part 1 (`40e26d9`, above); its part 2 (`981fbf2`, 02:10:17, CI run 49881342308
created 19:12:02Z) adds only counts and the prompt hash, and on timestamps alone it is too
close to call (gap A 332 s, gap B 227 s). But the run refuses unless HEAD is on a freshly
fetched `origin/main`, and its start line (`2f2eb46`) names `981fbf2` as HEAD, so part 2 was
on GitHub before the first judge request. The new answers were generated after part 1 was
pushed (the first generator load at 02:04:25 by the PC's clock, about 19:05:59Z with the
night's 94 s offset; part 1's CI run at 19:05:23Z): about half a minute by mixed clocks, too
close to call from timestamps, though the session ran the push before starting the server. S24q's
run pushed its own start line (`1554d24`, 19:58:50Z by the PC's clock, about 91 s behind
GitHub's that night; CI run 49891449151 created 20:00:32Z) before its first judge request,
by the code, not by timestamps (`publish` returns only once `git push` has succeeded, and the
requests start after it; with the 91 s offset the model load, about 20:00:24Z, is some 8 s
before that CI run and 6 s before the push event GitHub logged, 20:00:30Z, so GitHub's
timestamps trail the push itself), and the judge's only model load is at 02:58:53 local, about four minutes after the registration's CI
run (19:54:40Z) by mixed clocks, about six with the night's 91 s offset. S24r's
fresh answers were generated after part 1 was pushed (the first generator's run id
20:36:53Z by the PC's clock, about 88 s behind GitHub's that night, so about 20:38:21Z; part
1's push event 20:38:12Z): about 9 s by mixed clocks, too close to call from timestamps,
though the session confirmed the push (`git merge-base --is-ancestor` against a freshly
fetched `origin/main`) before starting generation. Its part 2 (`d29bb9c`, 03:41:30) was on
GitHub before the first test judge request by the code: `run` refuses unless HEAD is on a
freshly fetched `origin/main`, and the start line (`b43acd8`, 20:41:43Z by the PC's clock)
names `d29bb9c`. S24s's fresh answers were generated about 5 min 20 s after part 1's push (the first
generator's run id 00:08:44Z by the PC's clock, measured that morning at about 90 s behind
GitHub's, so about 00:10:14Z; part 1's push 00:04:51Z by GitHub's activity API); its part 2
(`0615cba`, pushed 00:18:10Z) was on GitHub before the first test judge request by the code:
the start line (`8e7828c`) names `0615cba` as HEAD.
