# S24l pre-registration: a prompt that calibrates refusal, against a control sentence

Committed and pushed before any model answered with either new prompt, and before the
same-session default runs below (2026-12-15). Like S24k, this needs new runs.

## The failure, and what is already known

The default prompt ends with a refusal line: "If <context> doesn't answer the question, reply
only with: Not found in the PDP Law." (and the same in Indonesian). Two things went wrong
around it:

- **False refusals.** In S24f (the 40 held-out questions, reranker on) the default refused 5
  questions whose gold clause was in its context.
- **Pushing for fuller answers cost correct refusals.** `--sentences` (S24d, the 60) and
  `--cited-sentences` (S24f, the 40) each turned 2 of the default's refusals of questions
  *without* the gold clause in the context into answers citing a clause that doesn't
  support them.

S24k's lesson is that one added sentence moves many unrelated answers (37 of 70 on the 60,
18 of 50 on the 40), so a prompt arm can't be judged against the default alone. This test
adds a control arm: a neutral sentence of the same length in the same place.

Known before this was written, from saved results (S24k's same-session default runs,
`docs/results/pasal-1-prompt/{golden,heldout}/default.json`, whose answers have been read):

- With this setup (no reranker), the gold clause is in the context for 52 of the 60 and 35
  of the 40 answerable questions (87). The default refused 6 of those 87: en-18 and en-22
  on the 60; ho-id-16, ho-id-18, ho-en-11 and ho-en-13 on the 40.
- The gold clause is not in the context for 13 (8 + 5). The default refused 8 of them:
  id-03, id-27, en-09, en-14, ho-id-02, ho-id-03, ho-id-11, ho-id-14.
- It refused all 10 unanswerable questions in both sets.
- Retrieval doesn't depend on the prompt, so these 87 and 13 are the same in every run
  below (the script checks that the contexts match).

## The arms

Two opt-in flags. Each adds one sentence to the system prompt after the citation rules and
before the refusal line (where `--cite-pasal-1` goes), in the question's language, for every
question:

- **`--calibrate-refusal`**
  - en: "Use the refusal line below only when no excerpt in <context> addresses the
    question; when one does, answer from the excerpts that do and cite them."
  - id: "Gunakan kalimat penolakan di bawah hanya jika tidak ada kutipan di dalam <context>
    yang membahas pertanyaan; jika ada, jawab dari kutipan yang membahasnya dan beri
    sitasinya."
- **`--control-sentence`**, the placebo: true of every prompt, and about the context's
  layout, not about answering, refusing or citing.
  - en: "The excerpts in <context> are listed in the order in which the search returned
    them, and they are separated from one another by single blank lines."
  - id: "Kutipan di dalam <context> disusun sesuai urutan yang dikembalikan oleh mesin
    pencarian, dan setiap kutipan dipisahkan dari kutipan yang ada di sebelahnya oleh satu
    baris kosong."

Both are 26 words in each language; in characters, 147 and 147 in English, 174 and 178 in
Indonesian. Token counts weren't measured. The Indonesian is Claude's; no native speaker
checked it. The default prompt stays byte-identical (tests check that each variant is the
default plus its sentence).

## The setup

The project's default retrieval, as S24k: clause chunks, dense retrieval, no reranker,
k = 5; qwen2.5:7b-8k answers and qwen2.5:14b-8k judges, at an 8,192-token context,
temperature 0, seed 0. Six runs, in this order: on the 60 (`data/golden/questions.yaml`)
the default, `--calibrate-refusal`, `--control-sentence`; then the same three on the 40
(`data/golden/heldout.yaml`). Each run also answers the 10 unanswerable questions
(`data/golden/unanswerable.yaml`; the only unanswerable set, so the same 10 in both sets).

All on one private Ollama server (port 11435, `LLAMA_ARG_CACHE_RAM=0`,
`OLLAMA_MAX_LOADED_MODELS=1`), replies in a cache of their own (`data/cache/s24l`). For
memory, all six runs' answers are made first (the generator unloaded and reloaded before
each run), then the 14B judge grades all six (unloaded before each run), loaded only when
the PC's committed memory is at or under 28.0 GB. Reports go to
`docs/results/refusal-prompt/{golden,heldout}/{default,calibrate-refusal,control-sentence}.json`.
If the memory watchdog stops or unloads anything during a run, all six runs' replies are
thrown away and all six are made again. The default re-run is reported against S24k's, not
tested.

## The rule

A question is **refused** when its answer contains a refusal line (`generate.refused`, as
recorded in each report).

1. **Primary.** On the 87 answerable questions with the gold clause in the context, pooled
   across both sets (each question is one pair), refusals under `--calibrate-refusal`
   against `--control-sentence`, by the exact two-sided McNemar test
   (`generation_table.mcnemar`).
2. **Guard, citations.** Valid gold citation (`generate.valid_gold_citation`, scored as
   recorded, no S24i or S24j reading) on all 100 answerable questions, calibrate against
   control, by the same test.
3. **Guard, answers without the gold clause.** On the 13 answerable questions without the
   gold clause in the context, a count, not a test: the calibrate arm answers (doesn't
   refuse) at least 3 more of them than the control arm.
4. **Floors**, each set's calibrate run: at least 9 of the 10 unanswerable questions refused,
   and a mean judge faithfulness of at least 4.5 on that set's answerable questions.
5. **Verdict**, in this order: "fails a floor" if a floor is missed in either set; "worse on
   citations" if guard 2 is p < 0.05 with more questions right only under the control;
   "answers without the gold clause" if guard 3 is met; "better" if the primary is p < 0.05
   with more questions refused only under the control; "worse" if the primary is p < 0.05
   the other way; otherwise "no detectable difference".
6. **What it decides.** Only "better" is a pass. The code's default doesn't change in this
   session whatever the verdict (the gate's recordings depend on the prompt). On a pass the
   README recommends `--calibrate-refusal`, and making it the default, with the gate
   re-recorded, is left to a later session. Anything else: the flag stays opt-in and not
   recommended. `--control-sentence` is a placebo and is never recommended for answers.

## Power, known before the run

The primary is unlikely to pass. Exact McNemar reaches p < 0.05 only at 6 to 0, 7 to 0,
8 to 1, 9 to 1, 10 to 2 or wider. If the control refuses about as many of the 87 as the
default did (6), a pass needs the calibrate arm to answer nearly all of them and refuse
almost none the control answers. Guard 2, on 100 pairs, can see only a large loss (the same
thresholds). Guard 3 is a count because on 13 questions a test could see only 6 to 0.

## What it shows and what it doesn't

- It tests one wording, on one model and one retrieval setup, against one placebo. A
  different control sentence could move answers differently; one control measures how much
  *a* neutral sentence moves them, not every one.
- An answer counted as "not refused" isn't necessarily right: guard 2 and the reported
  checks below say whether the new answers cite their gold clause, and the judge whether
  they are faithful.
- The 10 unanswerable questions are off-topic (none is about data protection), so they
  can't show whether the sentence makes the model answer in-topic questions the law doesn't
  cover; the 13 answerable questions without their gold clause are the nearest check here.
  In-topic unanswerable questions written by a person remain What's next 1.

## Reported, not tested

- Per set and pooled: refusals among the 87 and the 13, for each arm, with McNemar counts
  and p for calibrate against the default and the control against the default.
- For every question the calibrate arm answers and the control refuses (and the other way):
  whether the answer has a valid gold citation, and its judge faithfulness.
- Answers changed against the default, by arm (the control's count is the churn a neutral
  sentence causes).
- Valid gold citation, faithfulness, helpfulness and citation precision per run, and
  unanswerable refusals for every arm.
- The default re-run against S24k's (identical answers, valid gold citations).

## Expectation, written before the run (not part of the rule)

The calibrate arm answers 2 to 4 of the 6 false refusals and the control moves 0 to 2 either
way, so p > 0.05 and "no detectable difference". The calibrate arm turns 1 or 2 of the 8
refusals without the gold clause into answers (under guard 3's limit), still refuses all 10
unanswerable questions, and changes about as many unrelated answers as the control does.
