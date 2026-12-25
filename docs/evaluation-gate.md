# The evaluation gate, in full

This was
moved here from the README on 2026-12-25, word for word apart from link targets, so "this
README", "above", "below" and "What's next" mean the README as it was then (What's next is now in
the [build log](build-log.md#whats-next-as-the-readme-had-it-until-2026-12-25)).

## The evaluation gate

Every push runs a regression subset in CI (`pdp-rag gate`, the `eval-gate` job): every
third golden question (20: 10 Indonesian, 10 English) and the 10 unanswerable ones, through
the default setup, scored like the full evaluation. It needs no GPU and no Ollama because it
replays recorded model calls from [`gate/`](../gate/): bge-m3's vectors for every clause and
question (378 KB, rounded to 4 decimals) and the generator's and judge's replies
(llm-evalkit's reply cache, keyed by the exact prompt). The replay never calls a model,
even on a machine where Ollama is running. The gate fails when:

- a measure differs from [`gate/recorded.json`](../gate/recorded.json), up or down: the
  replay is deterministic, so a change in the parser, the checks or the scoring shows as a
  changed number, never as noise;
- or a change makes a prompt that wasn't recorded (a new chunking, a reworded system
  prompt, a different retrieved context): it names the questions and asks for a re-record.

`pdp-rag gate --record` records everything afresh with the real models into a staging
folder, about a minute: bge-m3 for every vector, then every answer and grade. The staging
folder replaces the recordings only if it is complete and no measure falls below its floor
in [`gate/floors.json`](../gate/floors.json); otherwise the old recordings stay as they were.
So a re-recording (a new model, prompt or setup) may move the measures, but not below the
floors: each is the first recorded value less one question (0.05), one unanswerable
question (0.1), or 0.2 on the judge's 1-to-5 scale.

| Measure (gate subset) | Recorded | Floor |
|---|---|---|
| hit@3 (retrieval) | 0.80 | 0.75 |
| recall@5 (retrieval) | 0.85 | 0.80 |
| Valid gold citation (answers) | 0.75 | 0.70 |
| Faithfulness (judge, 1 to 5) | 4.58 | 4.38 |
| Answers in the question's language | 1.00 | 0.95 |
| Unanswerable questions refused | 1.00 | 0.90 |

A replay catches what code changes: the parser, the checks, the scoring, the retrieval.
It can't catch a model that got worse; that needs a re-record, which is also how a
deliberate change gets its new baseline, in a commit a reviewer sees. The gate's database
is the tests' scratch one (`pdp_test`), which it overwrites; don't run it at the same time
as the tests.

## What it doesn't see (added 2026-12-26)

The gate compares the six measures in the table and nothing else, so "a change in the parser, the
checks or the scoring shows as a changed number" holds only for a change that moves one of them.
Tried on a scratch copy, with an exact in-memory search in place of pgvector, it still passes when:

- the check that a citation was in the retrieved context always says yes, or always no;
- the exact-format check always says no;
- MRR, nDCG@10, hit@1, hit@5, hit@10 or the clause-level hit@3 are all zero;
- the unanswerable set is cut from 10 questions to 1 (the refusal rate stays 1.00);
- a measure is missing from `recorded.json`, or the file is `{}`: only the measures it names are
  compared, which leaves the floors.

Unit tests cover the first two, and MRR, nDCG, hit@1 and the clause-level hit@3. A diff that touches
`gate/recorded.json` or `data/golden/` needs a reader.
