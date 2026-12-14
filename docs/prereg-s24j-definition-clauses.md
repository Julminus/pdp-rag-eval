# S24j pre-registration: Pasal 1 cited with its definition number as a clause

Committed before any saved answer was scored with the rule below (2026-12-14). No new model
run: this scores the answers already saved under `docs/results/`, like S24i
(`docs/prereg-s24i-definition-citations.md`).

## The failure

Pasal 1 is the definitions article: definitions 1 to 11, numbered (angka), with no clauses
(ayat). The commoner form of S24i's failure cites definition N as a clause of Pasal 1:
`[Pasal 1 ayat 7]` for definition 7. The citation check reads it as Pasal 1 clause 7, which
doesn't exist, so the citation is invalid and the answer can't count as a valid gold
citation, even when Pasal 1 is the gold article.

How the gold and the scorer treat it: every golden question whose gold is a definition
writes it as `{pasal: 1, ayat: null}` (the whole article; e.g. en-01, en-02, id-01, id-02).
The scorer is article-level for gold (`gold_cited`: a cited article is a gold article) and
clause-level for validity (`valid`: the cited clause exists). So `[Pasal 1 ayat 7]` is
gold-cited but not valid; read as `Pasal 1` (no clause) it is valid and gold-cited.

## How often, in the saved answers (counted before this rule was written)

S24i's review counted bracketed `Pasal 1 ayat N` in the 1,760 saved answers (26 runs): 34
answers, on 4 questions: en-01 (17), en-02 (10), id-01 (6), id-02 (1). Their gold is known
(above, Pasal 1 for all four), and these are definition questions, so the direction is
close to certain. This is a count of what the rule changes, not a blind test.

## The rule

A separate opt-in flag, `pdp-rag generate --definition-clauses`
(`generate.check(..., definition_starts=...)`; empty, the default, turns it off). Separate
from S24i's `--definition-citations` so that S24i's numbers and results file stay exactly
reproducible. A citation `(Pasal 1, ayat N)` is read as `Pasal 1` (no clause) when both hold:

1. 1 <= N <= the number of definitions in Pasal 1 (11);
2. definition N was shown: the start of its line in the law, `"N. <term> adalah"` (e.g.
   `10. Organisasi Internasional adalah`, up to and including the first "adalah"), appears in
   the text of some chunk the model was shown, with whitespace collapsed.

Condition 2 is how "shown" works with windows that hold only some definitions: a 256-word
window labelled `Pasal 1` holds definitions 1 to 9 and the one labelled `Pasal 1-4` holds 10
and 11, so `[Pasal 1 ayat 10]` is read only when the second was shown. The start of a
definition line (with its number and term) appears nowhere else in the law, so other
articles' numbered points (Pasal 2's "1.", "2.") don't count. A definition whose start was
cut off by a window boundary counts as not shown. The clause chunk `Pasal 1` holds all 11.

Nothing else changes: not other citations, not Pasal N citations (S24i's form), not the
strict-format check. The rule reads no gold, no question text and no answer text beyond the
citation. For saved answers the shown text is rebuilt from each row's context labels by
chunking the law with the run's strategy (`chunking.chunk`; each label is one chunk).

## Scoring

`scripts/definition_clauses.py` rescores every saved answer file (the same 26 as S24i)
with the rule off and on, into a new file `docs/results/definition-clauses.json`; no
existing results file changes.

1. Check first: with the rule off, the recomputed `cited`, `valid`, `grounded`, `gold_cited`
   and `citation_precision` must equal the recorded ones on every answer; and every context
   label must map to exactly one chunk. If not, stop.
2. Primary: valid gold citation (`generate.valid_gold_citation`) per run, as recorded
   against with this rule alone, by the exact two-sided McNemar test
   (`generation_table.mcnemar`). Also per run: how many answers changed, and in which
   direction. Secondary, reported, not tested: S24i's and this rule together.
3. As in S24i the changes are few per run and the runs share questions, so no per-run test
   is expected to reach p < 0.05 and no pooled test is run; the result is the count.
4. The guard: answers whose valid gold citation goes from true to false (expected 0; a read
   citation only loses a clause number that doesn't exist). And which comparisons already
   reported in the README move.
5. The rule stays off by default. It reads the check, not the model.
