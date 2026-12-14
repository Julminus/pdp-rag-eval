# S24k pre-registration: a prompt that asks for `[Pasal 1]` on a definition

Committed and pushed before any model answered with the new prompt, and before the
same-session default runs below (2026-12-14). Unlike S24i and S24j, which rescored saved
answers, this needs new runs.

## The failure, and what is already known

Pasal 1 is the definitions article: definitions 1 to 11, numbered, with no clauses. Answers
cite a definition by its number: `[Pasal 10]` for definition 10 (S24i: 11 of 1,760 saved
answers) or `[Pasal 1 ayat 7]` for definition 7 (S24j: 34 answers). The check reads the
first as Pasal 10 (valid, not gold) and the second as a clause that doesn't exist (not
valid). S24i and S24j added opt-in readings of the check; neither changes what the model
writes. This tests the other side: one instruction in the system prompt that asks the model
to cite a definition as `[Pasal 1]`.

Known before this was written, from saved results (no new answer read):

- The questions whose gold includes Pasal 1 (from the question files, not from answers):
  on the 60, id-01, id-02, en-01, en-02 and en-03 (Pasal 19 and Pasal 1); on the 40,
  ho-id-19, ho-en-01 (Pasal 18 and Pasal 1) and ho-en-18. Eight questions.
- On the 60, the last run of this exact setup (S24d's default re-run,
  `docs/results/sentences/default.json`) had a valid gold citation on id-01, id-02 and
  en-03, and not on en-01 or en-02 (en-02 cited `[Pasal 1 ayat 7]`). That file's answers
  have been read in earlier sessions.
- On the 40, no answer has been made with this setup (no reranker). S24f answered them with
  the reranker on, and every run cited `[Pasal 10]` on ho-en-18. S24h ranked the 40 with
  dense retrieval (no answers), so which chunks this setup retrieves on them was known.

## The variant

An opt-in flag, `pdp-rag generate --cite-pasal-1`. It adds one sentence to the system prompt
after the citation rules and before the refusal line (where `--sentences` and
`--cited-sentences` go), in the question's language, for every question (the model isn't
told which questions are definitions):

- en: "Cite a definition from the excerpt labelled [Pasal 1] as [Pasal 1] alone, without
  the definition's number: not [Pasal 1 ayat N] or [Pasal N]."
- id: "Sitasi definisi dari kutipan berlabel [Pasal 1] sebagai [Pasal 1] saja, tanpa
  nomor definisinya: bukan [Pasal 1 ayat N] atau [Pasal N]."

The Indonesian is Claude's; no native speaker checked it. Nothing else changes, and the
default prompt stays byte-identical (a test checks that the variant is the default plus this
sentence).

## The setup

The project's default retrieval: clause chunks, dense retrieval, no reranker, k = 5;
qwen2.5:7b-8k answers and qwen2.5:14b-8k judges, at an 8,192-token context, temperature 0,
seed 0 (`scripts/variants.sh`, as S24d). Four runs in one session, in this order:

1. the 60 (`data/golden/questions.yaml`) with the default prompt;
2. the 60 with `--cite-pasal-1`;
3. the 40 (`data/golden/heldout.yaml`) with the default prompt;
4. the 40 with `--cite-pasal-1`.

Each run also answers the 10 unanswerable questions (`data/golden/unanswerable.yaml`), used
only for the refusal floor. All on one private Ollama server (port 11435,
`LLAMA_ARG_CACHE_RAM=0`), replies in a cache of their own (`data/cache/s24k`), both models
unloaded before each run. Reports go to `docs/results/pasal-1-prompt/{golden,heldout}/
{default,cite-pasal-1}.json`. If the memory watchdog stops or unloads anything during a run,
all four runs' replies are thrown away and all four are made again. The baseline is the
default re-run in the same session, not a recorded file; how the 60's re-run compares with
S24d's recorded default is reported, not tested.

## The rule

The measure is valid gold citation (`generate.valid_gold_citation`, the S22/S24b measure),
scored by the check as recorded: no S24i or S24j reading.

1. **Primary.** On the 8 questions above, pooled across both sets (they are different
   questions, so each is one pair), the variant against the same-session default, by the
   exact two-sided McNemar test (`generation_table.mcnemar`).
2. **Guard.** On the other 92 answerable questions (55 of the 60, 37 of the 40), the same
   measure and test.
3. **Floors**, each run of the variant: at least 9 of the 10 unanswerable questions refused,
   and a mean judge faithfulness of at least 4.5 on that set's answerable questions.
4. **Verdict**, in this order: "fails a floor" if a floor is missed in either set; "worse
   elsewhere" if the guard is p < 0.05 with more questions right only in the default;
   "better" if the primary is p < 0.05 with more right only in the variant; "worse" if the
   primary is p < 0.05 the other way; otherwise "no detectable difference".
5. **What it decides.** Only "better" is a pass. The code's default doesn't change in this
   session whatever the verdict (the gate's recordings depend on the prompt); on a pass the
   README recommends `--cite-pasal-1` and making it the default, with the gate re-recorded,
   is left to a later session. Anything else: the flag stays opt-in and not recommended.

## Power, known before the run

The primary is very unlikely to pass. On 8 pairs, exact McNemar reaches p < 0.05 only at 6
to 0 or more (5 to 0 gives p = 0.0625; 7 to 1 gives 0.070). If the default's 3 valid gold
citations on the 60 repeat, at most 5 of the 8 can be gained, so a pass needs the default to
miss more of them than before, on the 40 or the 60. The result is then mostly the count:
gains, losses, and which questions. The guard can only see a large loss: 6 to 0, 9 to 1 or 10 to 2 are
the smallest that reach p < 0.05 (9 to 2 gives 0.065).

## Reported, not tested

- Per set: valid gold citation on all answerable questions, with the McNemar counts and p.
- A manipulation check: answers (answerable and unanswerable, all four runs) with a
  bracketed `Pasal 1 ayat N` citation, and answers where S24i's reading
  (`--definition-citations`) would read a bare `[Pasal N]` as definition N; how many cite
  `[Pasal 1]` exactly.
- The primary and the guard again with S24i's and S24j's readings both on, to see whether
  the prompt adds anything over the opt-in checks.
- Refusals of answerable questions, faithfulness and helpfulness per run; and the 60's
  re-run default against S24d's recorded one (identical answers, valid gold citations).

## Expectation, written before the run (not part of the rule)

The prompt fixes en-02's `[Pasal 1 ayat 7]` and ho-en-18's `[Pasal 10]`, if those come back
in the default: 1 to 3 gains, no losses on the 8, p > 0.05, so "no detectable difference".
Elsewhere, within 2 or 3 questions either way; a few answers may cite `[Pasal 1]` where a
definition isn't the point.
