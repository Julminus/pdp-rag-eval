# S24m pre-registration: BM25 weights below 0.25, and on 512-word windows

Committed and pushed before any retrieval with a weight that S24h didn't run, and before
any retrieval of 512-word windows on the 40 held-out questions (2026-12-15). Retrieval
only: no generator, no judge.

## The question

S24h chose a BM25 weight `w` in the hybrid's fusion,
`score = 1 / (60 + dense rank) + w / (60 + BM25 rank)`, on the 60 golden questions and tested
it on the 40 held-out ones. On clause chunks the 60 chose 0 (dense) in every setup. It left
two things open (README, What's next 2):

1. **Weights far below 0.25.** At `w` = 0.25, BM25's first result already adds about as much
   as the gap between dense ranks 1 and 21, so the grid's first step was coarse. At
   `w` = 0.02 the most BM25 can add (0.02 / 61) is about the gap between dense ranks 1 and 2.
2. **512-word windows**, where the plain hybrid led dense on the 60 without the reranker
   (52 against 48 of 60; Indonesian 28 against 25) and tied it with the reranker.

## Already known when this was written

- On the 60: every cell of `docs/results/matrix-s22.json`, including 512-word dense and
  hybrid (`w` = 1), with and without the reranker; S24h's clause hybrid at `w` = 0, 0.25,
  0.5, 0.75 and 1 (`docs/results/bm25-weight/`).
- On the 40: S24f's clause/dense top 5 with the reranker, and S24h's clause dense and
  hybrid at those five weights, in both settings. Every clause weight above 0 was behind
  dense on hit@3 on the 40 (without the reranker 29, 24, 22, 22 against 33; with it 33, 33,
  32, 32 against 34). **So the clause family below is not fresh on the 40**: the decision
  to test it was made after those results were seen. The weight is still chosen on the 60
  alone, by the mechanical rule below.
- Not computed on either set: any weight between 0 and 0.25. Not computed on the 40: any
  ranking of 512-word windows.
- With 11 windows of 512 words, any three hold about a quarter of the law; a random
  ranking scores 0.37 at hit@3 on the 60. The reranker reads the top 20 candidates, which
  for 512-word windows is all 11, so with the reranker the weight can change the order only
  through windows the reranker scores the same (its fp16 scores tie sometimes; the saved
  matrix's 512 dense and hybrid reranked top 5 differ on 1 of 60 questions, id-18, at
  rank 5). That setting is expected to tie and is kept because S24h ran both settings.

## The setup

`pdp-rag evaluate --strategies structural fixed-512 --retrievers dense hybrid
--bm25-weight <w> --rerank BAAI/bge-reranker-v2-m3`, once per weight, on the 60
(`data/golden/questions.yaml`, embedding cache `data/cache`) and on the 40
(`data/golden/heldout.yaml`, cache `data/cache/s24f`), bge-m3 for dense, the top 10 kept,
reports in `docs/results/bm25-low-weight/{questions,heldout}-w<w>.json`. All of the 60's
runs, and the choice, are committed and pushed before any run on the 40.

**The grid** is `w` = 0, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.5, 0.75, 1, the same for both
families. For clause chunks, 0.25 and above repeat S24h (and are checked against it); on the
60 none of them beat 0 in S24h, and a tie goes to the lower weight, so they can't be chosen:
the clause family is in effect the weights below 0.25.

**Two families, two settings each (four cells):** clause chunks and 512-word windows, each
without the reranker and with bge-reranker-v2-m3 over the top 20.

## The rule

Analysis code: `scripts/bm25_low_weight.py` (`select`, then `confirm`), committed before the
runs. hit@3 is article level, as in the README.

1. **Check first, on the 60, before the choice.** Each run's dense cell, and its hybrid at
   `w` = 0, must give the matrix's dense cell for that chunking and setting, question by
   question (top 5 and hit@3); 512-word hybrid at `w` = 1 must give the matrix's 512 hybrid
   cell; clause hybrid at 0.25, 0.5, 0.75 and 1 must give S24h's. If not, stop before the 40
   and find out why.
2. **The choice, on the 60, for each of the four cells on its own:**
   - a. **primary:** the `w` with the highest mean hit@3 over the 60; a tie goes to the lower
     weight;
   - b. **secondary, Indonesian:** the same rule on the 30 Indonesian questions alone (each
     question's labelled language).
3. **The tests, on the 40,** each chosen weight against dense, on hit@3, question by
   question, by the exact two-sided McNemar test (`generation_table.mcnemar`): the primary
   weight on all 40; the Indonesian weight on the 20 Indonesian held-out questions. A chosen
   weight of 0 *is* dense (the same ranking): its test isn't run, and "the 60 chose dense"
   is the result, as in S24h.
4. **The decision.** Eight tests are registered (four cells, primary and Indonesian), so each
   is read at p < 0.05 / 8 = 0.00625. An answer-level test of a configuration is justified
   only if its chosen weight is above 0 and beats dense on the 40 (or the 20) at that level,
   with more questions right only in it. That needs at least 9 to 0, 12 to 1, 14 to 2,
   16 to 3 or 18 to 4, whatever the number of pairs. Otherwise: no answer-level test.
5. **Nothing changes in this session** whatever the result: `--bm25-weight` defaults to 1,
   `generate` keeps clause/dense. A pass for a 512-word configuration would justify an
   answer-level test of it against 512-word dense on the 40, not a change of the project's
   default, which also has to weigh 512-word windows' 7.4 times the context of clauses.
6. **Reported, not tested:** hit@5, MRR and (clauses) clause-level hit@3 of each chosen
   weight and of dense; every weight's scores on the 40, by language too, as exploratory
   (which weight the 40 would have chosen); the plain hybrid (`w` = 1) on the 40.

Not registered, dropped from S24h: tests against the plain hybrid. On clauses they only
restated the known English loss, and they decided nothing.

## Power, known before the run

Low. On the 60 the 512-word plain hybrid and dense differed on 16 questions (10 against
6). If the 40 split in the same proportion, about 11 questions would differ, roughly 7
against 4, far from 12 to 1. A pass needs an effect several times larger than the 60
showed. The Indonesian tests, on 20 pairs, can pass only at 9 to 0 or wider.

## Expectation, written before the run (not part of the rule)

- Clauses: the 60 choose 0 or a weight of 0.1 or less, by at most one question, in both
  settings; if a weight above 0 is chosen, the 40 give a difference of 0 to 2 questions,
  n.s.
- 512-word windows without the reranker: the 60 choose a weight of 0.5 or more; on the 40
  it beats dense by 1 to 4 questions, n.s. With the reranker: every weight ties on the 60
  and the 60 choose 0.
- Indonesian: the same weights or lower; n.s. everywhere.
- So the expected verdict is "no answer-level test", and the useful outcome is closing
  What's next 2's open retrieval question with a number.
