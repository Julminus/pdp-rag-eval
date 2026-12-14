# S24i pre-registration: Pasal 1 cited by its definition number

Committed before any saved answer was scored with the rule below (2026-12-14). No new model
run: this scores the answers already saved under `docs/results/`.

## The failure

Pasal 1 is the law's definitions article: definitions 1 to 11, numbered, with no clauses. An
answer sometimes cites definition N as if it were a separate article, `[Pasal 10]` for
definition 10 (Organisasi Internasional). The citation check reads it as Pasal 10, which
exists, so it is valid but not grounded and not a gold article.

## How often, in the saved answers (read before this rule; no gold looked up)

A scan of the 26 saved answer files (generation-s21, the 18 S22 cells, variants, sentences,
held-out) for bracketed citations `Pasal N` with no clause, 2 <= N <= 11, where Pasal 1 was in
the context and Pasal N was not: 11 answers, on 4 questions.

| question | runs | answer cites | definition N of Pasal 1 |
|---|---|---|---|
| en-02 | fixed-256 dense+rerank, fixed-256 hybrid+rerank | `[Pasal 7]` | 7, Setiap Orang |
| en-03 | fixed-256 dense | `[Pasal 5]` | 5, Prosesor Data Pribadi |
| id-02 | fixed-256 hybrid; fixed-512 bm25+rerank, dense+rerank, hybrid+rerank, hybrid | `Prosesor Data Pribadi [Pasal 5]` | 5, Prosesor Data Pribadi |
| ho-en-18 | held-out default, neighbours, cited-sentences | `[Pasal 10]` | 10, Organisasi Internasional |

What was already known: the README says every held-out run cites `[Pasal 10]` on en-18
"definition 10 of Pasal 1", and that the answer counts as valid but not gold, so en-18's gold
is known to include Pasal 1. The gold of en-02, en-03 and id-02 was not looked up for this.

## The rule

Chosen over a prompt change because it needs no new model run, and is deterministic.
`generate.check(..., definitions=n)` with `n` the number of definitions in Pasal 1 (11; 0, the
default, turns it off, so no recorded number changes). A bracketed citation is read as
Pasal 1 (no clause) instead of Pasal N when all three hold:

1. it names Pasal N with no clause number, 2 <= N <= n;
2. Pasal 1 was in the context the model was shown (its clause chunk, or a window covering it);
3. Pasal N was not in that context.

Nothing else changes: not the other citations, not the strict-format check (it reads the
answer's text). The rule reads no gold, no question text and no answer text beyond the
citation. Condition 3 is the guard against turning a right citation wrong: a Pasal N the
model was shown is always kept as Pasal N. A citation the rule changes was ungrounded before.
It could still have been a gold article (cited from memory); the guard below counts that.

## Scoring

`scripts/definition_citations.py` rescores every saved answer file with `n = 0` and `n = 11`,
rebuilding the context from each row's saved labels. Output: a new file,
`docs/results/definition-citations.json`; no existing results file changes.

1. Check first: with `n = 0` the recomputed `cited`, `valid`, `grounded`, `gold_cited` and
   `citation_precision` must equal the recorded ones on every answer. If not, stop and find out
   why before reading the `n = 11` numbers.
2. The measure is valid gold citation (`generate.valid_gold_citation`, the S22/S24b measure),
   per run, without the rule against with it, question by question by the exact two-sided
   McNemar test (`generation_table.mcnemar`). Also reported per run: grounded, and how many
   answers the rule changed.
3. Expected: at most 1 to 3 changed answers per run, so no per-run test can reach p < 0.05
   (3 to 0 is p = 0.25). The runs share questions, so no pooled test either. The result is the
   count of answers that change, in each direction, not a significance claim.
4. The guard: the number of changed citations that named a gold article before, and of
   answers whose valid gold citation goes from true to false. Both are expected to be 0; if
   either is not, the rule fails its own condition and stays off.
5. Whatever the result, the rule stays off by default in this session. It is a reading of
   the check, not of the model: it changes what the check credits, not what the model wrote,
   and it would count `Prosesor Data Pribadi [Pasal 5]` as citing Pasal 1 whether or not a
   reader would.
