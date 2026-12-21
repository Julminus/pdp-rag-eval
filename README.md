# pdp-rag-eval

A bilingual (Indonesian and English) assistant that answers questions about Indonesia's
Personal Data Protection Law, **UU No. 27 Tahun 2022 (UU PDP)**, and is asked to cite the
articles it relies on. Retrieval and answers are measured, not assumed: a 60-question
golden set, 18 retrieval setups, each scored on retrieval and on answers, citations checked
in code, answers scored by [llm-evalkit](https://github.com/Julminus/llm-evalkit), and an
evaluation gate in CI. Claude Code wrote the code, the tests and this README, and Claude
wrote the golden set and the 40 held-out questions, which no lawyer or native speaker has
read yet ([How this was built](#how-this-was-built), [Limits](#limits)).

[![CI](https://github.com/Julminus/pdp-rag-eval/actions/workflows/ci.yml/badge.svg)](https://github.com/Julminus/pdp-rag-eval/actions/workflows/ci.yml)
![Python 3.11 | 3.12 | 3.13](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![pgvector](https://img.shields.io/badge/postgres-17%20%2B%20pgvector-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

> **Not legal advice.** A model answering from a statute can be wrong; the numbers below say
> how often.

![The chat page: an English question, the answer citing Pasal 8, the citation checked](docs/img/ui-s23.png)

| At a glance | | Source |
|---|---|---|
| Default setup (clause chunks, dense retrieval, qwen2.5:7b) | answers **43 of the 60** golden questions (0.72) with citations that all exist in the law and include an expected ("gold") article (4,096-token context; 0.73 at the matrix's 8,192); refuses **10 of 10** off-topic questions | [Answers](#answers-with-citations-measured) |
| Retrieval | a gold article in the top 3 for **0.83** of the 60 (clause chunks, dense) | [Retrieval](#retrieval-measured-on-60-questions) |
| 18 setups (chunking × retriever × reranker) | none significantly better than the default on 60 questions; all six 512-word-window setups answer significantly worse (0.40 to 0.55) | [Matrix](#the-experiment-matrix) |
| What faithfulness scores miss | **4 of the 5** worst answers scored 4 or 5 of 5 on faithfulness: faithful to their context, which was the wrong part of the law or the wrong chunk; code checks catch citations to clauses that don't exist, but not a real clause cited for the wrong point | [Five worst answers](#where-it-goes-wrong-the-five-worst-answers) |
| Whole-article context and a cited-sentences prompt, each against the matrix's pick on 40 new questions written and committed first | "no detectable difference" for both (40 questions can't show a small gain) | [Details](#both-on-40-new-questions-measured) |
| An LLM judge checking each cited clause against what the answer says (the wrong-point citations code can't catch), five pre-registered tests | **No version is recommended as a screen yet.** In sample it was "fit as a screen", on the threshold (caught **11 of 15** wrong-point citations); on 312 new answers it **did not replicate** (caught 14 of 23, at least 17 needed). Another judge, a revised question and more context didn't fix it: the last, on 426 fresh answers, caught **41 of 45** but flagged **32 of 190** fully correct answers (at most 19 allowed), and the original check did the same on those answers (41 of 45, 27 of 190) | [Each test](#the-citation-check-test-by-test) |

## In brief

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
  best weight was 0, dense itself ([details](#a-bm25-weight-chosen-on-the-60-and-tested-on-the-40)).
  Smaller weights on clauses (the 60 chose 0.1), and 512-word windows (0.75), were then
  chosen the same way: on the 40, each found a gold article in the top 3 for exactly as
  many questions as dense, though dense left too few misses for a gain to reach the
  registered level ([details](#bm25-weights-below-025-and-on-512-word-windows)).
- All 18 pre-registered tests (S24u waiting for its labels) on one page, nulls included, with the commits that show which rules provably came first: [`docs/preregistrations.md`](docs/preregistrations.md).
- Every push re-scores a regression subset in CI from recorded model calls; the
  [diagram](#how-it-works) shows the pieces.

### The citation check, test by test

| Test | Result | Source |
|---|---|---|
| A judge checking each cited clause, from the law's text, against what the answer says (pre-registered, in sample) | "fit as a screen", on the threshold: caught **11 of 15** known wrong-point citations (at least 11 needed), flagged **15 of 172** answers the code checks call fully correct (limit 10%); by Claude's post hoc, non-blind reading, 10 of those 15 have real errors (7 wrong or incomplete answers, 3 right answers citing the wrong clause) | [Details](#a-check-of-what-an-answer-says-measured) |
| The same check on 312 new answers nobody had read (three other generators), catch set made by code (pre-registered) | **did not replicate**: "partial", caught **14 of 23** answers citing no gold article (at least 17 needed), flagged **12 of 178** fully correct answers (6.7%, limit 10%); no longer recommended as a screen. By Claude's post hoc, non-blind reading all 23 cite a clause for the wrong point (one borderline), and 6 of the 12 flags are real errors | [Details](#the-same-check-on-answers-nobody-had-read-measured) |
| The same check with another judge, gemma3:12b, on the same 312 answers (pre-registered; the answers already read) | "misses": caught **6 of 23** (at least 17 needed; qwen2.5:14b-8k caught 14), flagged **2 of 178**; it caught none of the answers qwen missed, so changing the judge to gemma3:12b doesn't close the gap (one other judge, 23 answers) | [Details](#the-same-check-with-another-judge-measured) |
| A revised question for the judge (is the clause about the question asked?), developed on those 312 answers and tested on 297 fresh answers from three other generators (pre-registered) | "catches, but flags too many correct answers": caught **17 of 22** (17 needed) but flagged **13 of 113** fully correct answers (at most 11); the first test's question on the same answers: 16 of 22, 12 of 113 ("partial"); no measurable difference between the two; neither recommended as a screen | [Details](#a-revised-question-for-the-check-tested-on-fresh-answers) |
| More shown to the judge (the other clauses the answer cites, and the clauses a cited one refers to), the first test's question unchanged, tested on 426 fresh answers from four other generators (pre-registered) | "catches, but flags too many correct answers": caught **41 of 45** (34 needed) but flagged **32 of 190** fully correct answers (at most 19); the first test's check on the same answers: 41 of 45, 27 of 190, the same verdict; the two can't be told apart (catches 1 against 1, flags 8 against 3, p = 0.23); no check recommended as a screen | [Details](#more-shown-to-the-judge-tested-on-fresh-answers) |

## The experiment matrix

Every results file, with how it was made, is listed in [`docs/results/README.md`](docs/results/README.md).

Every chunking × retriever × reranker cell, measured twice: does retrieval put a gold
article in the top 3, and does the generator then answer with valid citations that include
a gold article (the share of the 60 golden questions). From
[`docs/results/matrix-s22.json`](docs/results/matrix-s22.json) and
[`docs/results/generation-s22/`](docs/results/generation-s22/) (qwen2.5:7b answering and
qwen2.5:14b judging, both with an 8,192-token context, from
[`ollama/`](ollama/); reranker
[bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) over the retriever's
top 20; times on one RTX 5080):

![hit@3 for every chunking and retriever, without and with the reranker](docs/img/matrix-s22.png)

| Chunks / retriever | Reranker | hit@3 | Words in the top 5 | ms per question | **Valid gold citation**² | Refused (of 60) | Faithfulness |
|---|---|---|---|---|---|---|---|
| clause / dense |  | 0.83 | 343 | 11 | 0.73 | 6 | 4.74 |
| **clause / dense** | **yes** | 0.88 | 339 | 72 | **0.75** | 9 | 4.76 |
| clause / bm25 |  | 0.32 | 282 | 0 | 0.27 | 38 | 4.59 |
| clause / bm25 | yes | 0.52 | 364 | 49 | 0.45 | 30 | 4.90 |
| clause / hybrid |  | 0.65 | 380 | 11 | 0.57 | 17 | 4.81 |
| clause / hybrid | yes | 0.83 | 406 | 78 | 0.70 | 12 | 4.77 |
| 256 words / dense |  | 0.87 | 1,223 | 10 | 0.62 | 11 | 4.73 |
| 256 words / dense | yes | 0.90 | 1,248 | 86 | 0.68 | 10 | 4.66 |
| 256 words / bm25 |  | 0.47 | 1,216 | 0 | 0.32 | 28 | 4.56 |
| 256 words / bm25 | yes | 0.82 | 1,202 | 70 | 0.62 | 11 | 4.63 |
| 256 words / hybrid |  | 0.73 | 1,266 | 10 | 0.42 | 18 | 4.69 |
| 256 words / hybrid | yes | 0.90 | 1,250 | 85 | 0.68 | 9 | 4.63 |
| 512 words / dense |  | 0.80 | 2,542 | 10 | 0.47 | 13 | 4.77 |
| 512 words / dense | yes | 0.90 | 2,553 | 96 | 0.52 | 8 | 4.86¹ |
| 512 words / bm25 |  | 0.57 | 2,432 | 0 | 0.40 | 22 | 4.76 |
| 512 words / bm25 | yes | 0.85 | 2,433 | 80 | 0.50 | 11 | 4.88¹ |
| 512 words / hybrid |  | 0.87 | 2,549 | 10 | 0.55 | 10 | 4.70 |
| 512 words / hybrid | yes | 0.90 | 2,552 | 96 | 0.52 | 8 | 4.86¹ |

Every cell refused all 10 unanswerable questions. ms per question is retrieval only (the
question's embedding comes from a disk cache).
¹ Without en-15: the judge gave no usable grade for it (an empty failure mode, three
times) in these three cells. Its valid-gold-citation check is code, so that column still
counts all 60. The last five cells ran on 2026-12-11, after the first run was stopped for
memory; their answer and judge calls ran in a second process with the retrieval results
saved from the first, so the 14B judge never shared memory with the reranker (checked to
give a byte-identical report on an earlier cell). The reranked 512-word dense and hybrid
cells retrieved the same windows and gave the same 70 answers.
² Answered (not refused), every citation exists in the law, and one cites a gold article.
It checks citations, not whether the rest of the answer is right; the judge's faithfulness
covers that, as a cell average.

**The rule's pick: clause chunks, dense retrieval, reranker on.** The rule
([`scripts/generation_table.py`](scripts/generation_table.py)) was committed while the
answers were being generated, before any cell's scores were printed: qualify by refusing at
least 9 of the 10 unanswerable questions and averaging at least 4.5 on faithfulness, rank by
valid gold citations, and prefer fewer context words when a paired test can't tell two
cells apart (with 60 questions that test is weak, so "can't tell apart" can hide a real
difference of several questions). Over the 18 cells (all qualify), the pick
answers 0.75 of the questions with a valid gold citation, with 339 words of context; that is
the best of 18 on the same questions it was chosen on, so expect less on new ones. The last
five cells, added a day later, didn't change the pick.

**What the project uses: the same without the reranker.** The pick beats plain clause/dense
by one question (45 against 44 of 60; 5 against 4 discordant, p = 1.0) and 4 words. The rule
counts context words as the cost and not the reranker's: about 60 ms a question, torch and a
GPU. So the default stays clause/dense, a stated departure from the rule's pick on a
difference its own kind of paired test can't tell apart (the rule never compared the two:
plain clause/dense has more words); `--rerank` turns the reranker on.

What the matrix says:

- **Retrieval scores don't predict answers across chunkings.** With dense retrieval or the
  reranker, 256- and 512-word windows put a gold article in the top 3 about as often as
  clauses (0.80 to 0.90), but answer worse: 0.62 to 0.68 for 256 words, 0.47 to 0.55 for
  512 words. With 512-word windows and dense retrieval, 9 of 47
  answers cite nothing and 0.64 of them cite a gold article (the pick: 0.94). A window is
  many articles under one label, and the model has to find and name the right one.
- **The pick is not significantly better than its neighbours.** On the same 60 questions
  it differs from clause/dense without the reranker on 9 (5 against 4, exact McNemar
  p = 1.0) and from 256-word windows with the reranker on 12 (8 against 4, p = 0.39). It
  *is* better than every 512-word cell: against dense, 19 against 2 (p = 0.0002); against
  the best of them, hybrid without the reranker, 17 against 5 (p = 0.017); the default
  clause/dense beats all six too (p ≤ 0.027). The
  reranker costs about 60 ms per question and torch on a GPU; without it, clause/dense
  answers as well on this set.
- **The reranker rescues weak retrievers.** It lifts BM25 most (256 words: hit@3 0.47 to
  0.82, valid gold citations 0.32 to 0.62), because it reads the question and the chunk
  together in both languages, which BM25's word matching can't. Hybrid with the reranker
  catches up with dense; dense itself gains little.
- **Refusals follow retrieval.** The twelve cells with hit@3 of 0.80 or more refuse 6 to 13
  of the 60 answerable questions, whatever the chunking; BM25 on its own refuses 22 to 38,
  and on clauses still 30 with the reranker, because its context often holds nothing
  relevant.
- **The context size alone changes the wording.** Clause/dense here repeats S21's setup
  with an 8,192-token context instead of 4,096: 12 of its 70 answers changed, and one golden
  question flipped (0.72 to 0.73). A difference of a question or two between cells is that
  small, which is why cells are compared with a paired test. (A fresh rerun at the same
  setting hasn't been measured; S21's reruns came from the cache.)

Notes on the table: with 11 windows of 512 words, the reranker reorders all of them after
dense or hybrid retrieval, so those two reranked rows are the same ranking (59 of 60
questions; one fifth place differs), while BM25's list can be shorter (it drops windows with
no word in common). The two reranked 256-word rows share their context on 50 of the 60
golden questions (and all 10 unanswerable), so they aren't independent results either. The
`max_tokens_used` figures in these files add up the tokens of a judge's re-ask (they were
written before that was fixed), so a figure above 8,192 is two requests, not one cut prompt.

## Use it

```bash
make db && uv run pdp-rag ingest          # Postgres + the index (Ollama with bge-m3)
uv run pdp-rag serve                      # the API on 127.0.0.1:8000 (ollama pull qwen2.5:7b)
uv sync --extra ui && make ui             # the chat page on :8501
make app                                  # or both in Docker (compose profile "app")
```

Without `make` (Windows doesn't come with it), run the command listed under the same name in
the [`Makefile`](Makefile). In Windows PowerShell 5.1, run the two halves of a `&&` line one
after the other.

`POST /ask {"question": "...", "lang": "id" | "en" | null}` retrieves the top 5 clauses
(dense, the project's default), answers through llm-evalkit's Ollama provider with the
evaluation's prompts, and returns the answer, each citation checked (does it exist in the
law, was it retrieved), the clauses with their similarity, latency and tokens. The
language is detected from the question when not given. Every request, failed ones
included, is a row in Postgres (`traces`: question, retrieved ids and scores, answer,
citations, latency per stage, tokens, error), readable at `GET /traces`; `GET /health` is
503 until the index exists. Errors return the kind of failure and the trace id; the full
message, which can name hosts, goes only to the server log, and the trace keeps the kind.
`GET /traces` has no authentication and shows every question asked, so it stays on
127.0.0.1 (as compose publishes it). Measured by hand on one RTX 5080 with the models warm: 13 to 67 ms to
retrieve and 0.25 to 0.41 s to answer; the first request after a model load took 3.8 to 5.2 s.

The chat page shows the answer with each citation marked ✅ (in the law and retrieved),
⚠️ (in the law, not retrieved) or ❌ (not in the law), the retrieved clauses, and the
timings. A link with `?q=...` asks on load.

## The evaluation gate

Every push runs a regression subset in CI (`pdp-rag gate`, the `eval-gate` job): every
third golden question (20: 10 Indonesian, 10 English) and the 10 unanswerable ones, through
the default setup, scored like the full evaluation. It needs no GPU and no Ollama because it
replays recorded model calls from [`gate/`](gate/): bge-m3's vectors for every clause and
question (378 KB, rounded to 4 decimals) and the generator's and judge's replies
(llm-evalkit's reply cache, keyed by the exact prompt). The replay never calls a model,
even on a machine where Ollama is running. The gate fails when:

- a measure differs from [`gate/recorded.json`](gate/recorded.json), up or down: the
  replay is deterministic, so a change in the parser, the checks or the scoring shows as a
  changed number, never as noise;
- or a change makes a prompt that wasn't recorded (a new chunking, a reworded system
  prompt, a different retrieved context): it names the questions and asks for a re-record.

`pdp-rag gate --record` records everything afresh with the real models into a staging
folder, about a minute: bge-m3 for every vector, then every answer and grade. The staging
folder replaces the recordings only if it is complete and no measure falls below its floor
in [`gate/floors.json`](gate/floors.json); otherwise the old recordings stay as they were.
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

## The index, measured

From [`docs/results/ingest-s19.json`](docs/results/ingest-s19.json), on one Windows 11 PC
with an RTX-class GPU (bge-m3 through Ollama, Postgres 17 with pgvector 0.8.1 in Docker).

| What | Number |
|---|---|
| The law, parsed | **76 articles (Pasal), 156 clauses (ayat)**, 16 chapters (BAB); every load checks the articles run 1 to 76 and each article's clauses 1 to n |
| Errors found in the transcription and corrected | **6**: 2 that change the numbering a citation relies on, 4 in the wording (below) |
| Structural chunks (one per clause) | 156: a header line plus the clause, whose text is 7 to 304 words (median 22); embedded in **1.45 s** (107.7 chunks/s) |
| Fixed windows, 256 and 512 words, 32 overlapping | 24 and 11 chunks, embedded in 0.29 s and 0.20 s |
| Index size (all three strategies, HNSW, 1,024 dimensions) | 2.85 MB |

The tests (2026-12-21, a fresh clone on Windows with the ui extra): 282 pass without Postgres
and 29 skip (they need pgvector or Ollama); in CI, with pgvector, 301 pass at `eec4309` with
94% branch coverage (for a few hours after
S24r, CI's test jobs failed before any test ran, on Docker Hub's rate limit: see How this was
built). The pgvector tests run
in CI against a real pgvector, and 3 opt-in Ollama/bge-m3 tests use it too.

What it finds, before any tuning (`pdp-rag search`, structural chunks):

| Question | Top result | Right? |
|---|---|---|
| "How long does a controller have to notify a data breach?" (EN) | Pasal 46 ayat (1) | yes: written notice within 3 × 24 hours |
| "Data pribadi apa saja yang bersifat spesifik?" | Pasal 4 ayat (2) | yes |
| "What is the maximum fine for unlawfully collecting personal data?" (EN) | Pasal 67 ayat (1) | yes |
| "Apa saja hak subjek data pribadi?" | Pasal 8, then 6, then 15 ayat (1) | partly: the rights are Pasal 5 to 13; 8 and 6 are two of them, and 15 lists the exceptions to them |

Four questions are an anecdote; the golden set below is the measurement.

## Retrieval, measured on 60 questions

Three chunkings × three retrievers, each asked all 60 golden questions
([`data/golden/questions.yaml`](data/golden/questions.yaml): 30 Indonesian, 30 English,
57 different articles; every gold clause and quote is checked against the law when the
file loads). From [`docs/results/retrieval-s20.json`](docs/results/retrieval-s20.json),
with bge-m3 for dense retrieval:

| Chunks / retriever | hit@1 | hit@3 | hit@3 by chance | recall@5 | MRR | nDCG@10 | words in the top 5 |
|---|---|---|---|---|---|---|---|
| **clause / dense** | **0.77** | 0.83 | 0.06 | 0.84 | **0.82** | 0.81 | **343** |
| clause / BM25 | 0.25 | 0.32 | 0.06 | 0.32 | 0.29 | 0.31 | 282¹ |
| clause / hybrid | 0.45 | 0.65 | 0.06 | 0.67 | 0.56 | 0.58 | 380 |
| 256 words / dense | 0.72 | **0.87** | 0.23 | 0.91 | 0.81 | **0.83** | 1,223 |
| 256 words / BM25 | 0.32 | 0.47 | 0.23 | 0.49 | 0.42 | 0.47 | 1,216 |
| 256 words / hybrid | 0.52 | 0.73 | 0.23 | 0.80 | 0.66 | 0.72 | 1,266 |
| 512 words / dense | 0.57 | 0.80 | 0.37 | 0.90 | 0.71 | 0.77 | 2,542 |
| 512 words / BM25 | 0.35 | 0.57 | 0.37 | 0.65 | 0.51 | 0.61 | 2,432 |
| 512 words / hybrid | 0.53 | **0.87** | 0.37 | **0.94** | 0.70 | 0.76 | 2,549 |

A chunk counts as relevant if it contains a gold article. nDCG gives each gold article
credit once, at the first rank that covers it, against the best ranking the chunks allow.
"By chance" is what a random ranking of the same chunks scores: there are only 11 windows
of 512 words, so any three of them hold a quarter of the law. For clause chunks, the exact
gold clause is in the top 3 for 0.82 of the questions. ¹ BM25 returns fewer than 5 chunks
for 3 questions (no word in common).

What the table says, and what it doesn't:

- **Dense retrieval over clauses is the efficient choice so far:** the first result is right
  for 77% of the questions, with a seventh of the context of 512-word windows, from a chance
  floor of 6%. 256-word windows score about the same (0.87 at hit@3) at 3.6 times the context.
- **BM25 can't cross languages.** On the 30 English questions it finds a gold article in
  the top 3 once (0.03); on the Indonesian ones, 0.60. bge-m3 does both (0.83 on each).
- **Hybrid isn't free.** Fusing BM25 with equal weight (reciprocal rank fusion) drags clause
  retrieval from 0.83 to 0.65 (English: 0.83 to 0.57), because BM25's English rankings are
  noise. With 512-word windows it helps (0.80 to 0.87), from a chance floor of 0.37 and at
  7.4 times the context of clauses.
- **The top setups are not distinguishable on 60 questions.** Clause/dense and
  512-word/hybrid each find a gold article in the top 3 where the other doesn't on 4 and 6
  questions; an exact paired (McNemar) test gives p = 0.75. What does differ is the context
  each needs; [the experiment matrix](#the-experiment-matrix) measures what that context
  does to the answers.
- Run it yourself: `uv run pdp-rag evaluate --out results.json` (about 10 s once the
  index exists). The JSON has every question's top 5, the chance baselines, and scores by
  language, question type and difficulty.

## Answers with citations, measured

`pdp-rag generate` retrieves the top 5 clause chunks (dense), puts each under its label
(`[Pasal 46 ayat 1]`) and asks the generator, in the question's language, to answer only
from them, cite every statement with those labels, and reply with one fixed line
("Tidak ditemukan dalam UU PDP." / "Not found in the PDP Law.") when they don't answer the
question. Generation, caching and grading run through
[llm-evalkit](https://github.com/Julminus/llm-evalkit) (a dependency, pinned to a commit):
its runner, its automatic language check and its judge. The citation checks are this
repository's, and need no model.

Asked: the 60 golden questions, plus 10 the law doesn't answer
([`data/golden/unanswerable.yaml`](data/golden/unanswerable.yaml): GDPR fines, tax rates,
passports...). Generator qwen2.5:7b, judge qwen2.5:14b, both at temperature 0 and seed 0,
through Ollama on one RTX-class GPU (82 s to answer all 70, 125 s to grade them with 4
requests in flight; the command now grades one at a time, and these grades are the cached
ones; the
largest prompt plus reply used 1,923 and 3,035 of the models' 4,096 tokens). From
[`docs/results/generation-s21.json`](docs/results/generation-s21.json):

| | Golden questions (60) | Unanswerable (10) |
|---|---|---|
| Refused or flagged ("not found" anywhere in the reply) | 6 (0.10) | **10 (1.00)** |
| Answers citing at least one article in brackets | 53 of 54 (0.98) | – |
| Citations that exist in the law (all of an answer's) | 49 of 53 (0.92) | – |
| Citations that were in the retrieved context¹ | 52 of 53 (0.98) | – |
| Answers citing a gold article | 47 of 54 (0.87) | – |
| Share of cited articles that are gold (mean) | 0.86 | – |
| In the question's language (evalkit's check; 8 replies too short to tell) | 52 of 52 checked | 10 of 10 |
| Judge, 1 to 5, answers that aren't refusals: faithfulness / helpfulness / instruction following | 4.72 / 4.17 / 3.78 | – (all refusals) |

¹ An article without numbered clauses counts as covering any clause number, so three of the
answers below that cite a clause that doesn't exist still count as "in the context".

What that says:

- **It refused every out-of-scope question**, but all 10 are off the law's topic (tax,
  passports, GDPR). Gaps *inside* its topic, which are harder to refuse, aren't tested yet.
- **Refusal depends on retrieval.** For 8 golden questions no gold clause was in the
  context: the model refused 4 (id-03, id-27, en-09, en-14) and answered the other 4 from
  the wrong articles (id-11, id-12, id-17, en-07; none cites a gold article). id-03 shows the
  cost of clause chunks: Pasal 2 ayat (1) was retrieved, ayat (2), with the answer, wasn't.
  With a gold clause in the context (52 questions) it refused twice: en-22 rightly (the
  exceptions it asks about are in Pasal 50 ayat (1), which wasn't retrieved; only its other
  gold clause, Pasal 46 ayat (1), was), and en-18, which answered correctly with a citation
  and then added the refusal line.
- **Citations are mostly real, and code catches the rest.** Four answers cite a clause that
  doesn't exist: "Pasal 1 ayat 1" and "Pasal 1 ayat 7" (Pasal 1's definitions are numbered,
  but they aren't clauses), "Pasal 60 ayat 9", and "Pasal 23 ayat 1" (an article without
  clauses, and not in the context either). The judge flagged two of them (id-19, en-26) and
  missed the other two. The one answer without a bracketed citation (id-24) names its
  articles in prose.
- **Some answers are only a citation.** 6 of the 54 have fewer than 5 words outside their
  brackets, e.g. en-20: `[Pasal 46 ayat 3]`, and id-05:
  `[Terjawab berdasarkan Pasal 4 ayat 2 huruf a]` ("answered by ..."), which still counts as
  citing a gold article. They average 3.5 on helpfulness against 4.25 for the others, but one
  of them (en-07) is also a retrieval miss scored 1; without it, 4.0. The prompt's
  "briefly" may cause this; changing the prompt after reading these answers would tune it
  on the test set, so it was tested later as an opt-in flag, with its rule committed first:
  [a prompt that asks for full sentences](#a-prompt-that-asks-for-full-sentences-measured).
- **The judge is not a refusal grader.** llm-evalkit's rubric was written for chat: its
  lowest anchors name "a refusal" as a failure. Here the judge scored the 16 refusals
  anywhere from 1 to 5 on helpfulness, and gave a correct one (id-27, no gold in the
  context) faithfulness 1. So refusals are measured by the fixed line, and the judge means
  above leave them out.
- Indonesian answers kept the exact citation format less often than English ones (21 of 27
  cited answers against 25 of 26): a definition's number ("[Pasal 1 nomor 5]"), a point
  letter ("[Pasal 23 ayat 1 huruf b]") or two clauses in one bracket ("[Pasal 46 ayat 1
  dan 2]"). The parser reads all of those at the article and clause level; it learned these
  forms after the answers were read, which changes what the checks read, not what the model
  wrote.

One generator, one prompt and one retrieval setup; the experiment matrix varies the
retrieval (not the generator or the prompt). Run it
yourself with `uv run pdp-rag generate --out results.json` (Ollama with qwen2.5:7b and
qwen2.5:14b pulled). Replies are cached in `data/cache` (not committed), so a second run on
the same machine gives the same numbers in seconds; a fresh run elsewhere may differ
slightly, as Ollama's outputs do across machines and model loads.

## Where it goes wrong: the five worst answers

Of the 60 golden questions in
[`docs/results/generation-s21.json`](docs/results/generation-s21.json) (the default setup),
17 miss a valid gold citation. Some are honest refusals: the clause with the answer wasn't
retrieved, and the model said so. Five of the rest, picked by reading all 17 against the
law, are the ones most likely to mislead a reader: answers that give a wrong legal basis,
cite a real clause for the wrong point, cite something that doesn't exist, or don't answer.
Two more come close: id-25 (applies the rule for transfers abroad to a transfer inside
Indonesia) and id-11 (lists the rights instead of how to ask for them). Each is tagged with
[llm-evalkit's failure modes](https://github.com/Julminus/llm-evalkit), next to its judge's
tags; the last column is the same question in the matrix's reranked clause/dense run.

| Question | What the model said | What the law says | Cause | Failure mode (judge's tags; faithfulness) | With the reranker |
|---|---|---|---|---|---|
| id-12: when can the rights to erasure or to withdraw consent not be used? | The grounds on which a controller must refuse *access to change* data [Pasal 33] | The exceptions are in Pasal 15 ayat (1): defence, law enforcement, public interest, financial supervision, statistics and research | Retrieval: Pasal 15 wasn't in the top 5, and the model answered the nearest question instead of refusing | intent_misread (partial_completion; 5) | Refused, which is right for its context |
| en-29: can a company refuse my request to restrict processing? | Yes, on Pasal 33's grounds (safety, others' data, national security) | Pasal 41 ayat (2): another law forbids it, it endangers others' safety, or a written agreement rules it out | Generation: Pasal 41 ayat (2) was the third chunk; the model used the second (Pasal 33) | hallucination (partial_completion; 5) | Right: all three clauses of Pasal 41 in the context, cites ayat (2) |
| id-17: when asking for consent, what must a company tell people? | That it must be explained clearly, in simple language, other purposes included [Pasal 22 ayat 4] | Pasal 21 ayat (1): seven items (legal basis, purpose, kind of data, retention, details, processing period, the person's rights). Pasal 22 ayat (4) is about the request's form | Retrieval: Pasal 21 ayat (1) wasn't in the context; a real clause was cited for the wrong point, so the citation check passes it | intent_misread (partial_completion; 4) | Right: lists the seven items from Pasal 21 ayat (1) |
| id-19: an app for primary-school pupils: whose consent, and is children's data sensitive? | Parents' or guardians' consent [Pasal 25 ayat 2], correct; children's data is sensitive [Pasal 23 ayat 1 huruf b] | True in substance (Pasal 4 ayat (2) letter e lists children's data as *specific* data), but Pasal 23 is about void contract clauses and has no clauses at all | Both: the right article wasn't retrieved, and the model invented a source for a true fact | hallucination (hallucination; 3) | No invented citation, but hedged ("may be sensitive"). Without the reranker, the 8k run cites Pasal 33 instead: real, wrong, and passed by the check |
| en-07: can I take my data to a new provider? | `[Pasal 56 ayat 1] [Pasal 55 ayat 1]`, nothing else | Pasal 13 ayat (1) and (2): the right to get your data in a usable format and send it to another controller | Retrieval brought cross-border *transfer* clauses for a question about *portability*; the model cited them without a word | intent_misread, partial_completion (intent_misread, partial_completion, over_refusal; 5) | The right clause, `[Pasal 13 ayat 2]`, but still nothing else |

What the five have in common:

- **Faithful to the context is not right about the law.** The judge gave four of the five a
  faithfulness of 4 or 5: each answer does repeat something in its context. The context was
  the wrong part of the law, or the model picked the wrong chunk in it. Faithfulness scores
  can't replace a check against the gold clause.
- **Mostly retrieval, and the reranker helped every one.** Three are retrieval misses
  (id-12, id-17, en-07), one chose a wrong neighbour with the right clause in the context
  (en-29) and one is both (id-19). With the reranker, two became right, one an honest
  refusal, one found the right clause but still wrote no answer, and one dropped its
  wrong citation (already gone at 8k without the reranker, replaced by a real wrong one). Over all 60 questions the reranker still wasn't significantly better
  (45 against 44): it also turned 4 right answers wrong.
- **A real clause for the wrong point passes every check.** id-17's Pasal 22 ayat (4) exists
  and was retrieved, so it shows ✅, and so does the 8k run's Pasal 33 for id-19. Only a
  reader with the law, or a gold label, catches it.
- **Refusing would have been better in all four retrieval misses that were answered**
  (id-11, id-12, id-17, en-07): no relevant clause was in the context, and the system prompt
  says to refuse then. The unanswerable set (all off-topic) never tested that.

Two fixes for a real clause cited for the wrong point were then
[measured](#two-fixes-for-the-wrong-point-citations-measured): neither passed the rule set
before the runs; id-17 was answered right in the one run with the rest of its article in
the context; id-19 isn't fixed by either.

## Two fixes for the wrong-point citations, measured

Two changes aimed at id-17 and id-19 above, each an opt-in flag on `pdp-rag generate` and
each measured on its own against the default setup (clause/dense, no reranker, the 8k
models: [`structural-dense.json`](docs/results/generation-s22/structural-dense.json)):

- `--compare`: one more sentence in the system prompt: compare the excerpts and pick the one
  that answers the question before citing it, without writing the comparison out (so the
  reply keeps the form the citation checks read).
- `--neighbours`: each retrieved clause shown with the rest of its article (every ayat, each
  article once, in rank order). Retrieval is unchanged.

**The rule, committed before either ran**
([`scripts/variants_table.py`](scripts/variants_table.py), commit `646b625`): the measure is
valid gold citation on the 60 golden questions, compared with the baseline question by
question by the exact McNemar test; a variant is "better" only if p < 0.05 with more
questions right only in the variant, and it still refuses at least 9 of the 10 unanswerable
questions and averages at least 4.5 on faithfulness; "worse" if p < 0.05 the other way;
otherwise "no detectable difference". From
[`docs/results/variants/`](docs/results/variants/):

| Setup | Valid gold citation | Right only here / only in the baseline | p | Golden refused | Unanswerable refused | Faithfulness² | Helpfulness² | Clauses / words shown¹ | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | 44 of 60 (0.73) | – | – | 6 | 10/10 | 4.74 | 4.22 | 5 / 274 | – |
| `--compare` | 41 of 60 (0.68) | 1 / 4 | 0.375 | 9 | 10/10 | 4.88 | 3.80 | 5 / 274 | no detectable difference |
| `--neighbours` | 49 of 60 (0.82) | 6 / 1 | 0.125 | 6 | 10/10 | 4.81 | 4.24 | 9.4 / 385 | no detectable difference |

¹ Means over all 70 questions, of the words the model sees (a clause's text, without the
header line that the matrix's "words in the top 5" counts, so 274 here and 343 there for the
same context).
² The judge's grades. The variants' came from a judge unloaded and reloaded between
questions for memory (see "How it ran" below), and the judge reads each
run's own system prompt and context, so these can move a little; valid gold citation is
computed by code and can't.

Neither passes the rule, so the default stays as it is. What happened:

- **The compare prompt scored lower, not higher** (41 against 44, not significant). It
  changed 43 of the 70 answers, and 14 of its answers have fewer than 5 words outside their
  citations against the baseline's 6 (helpfulness 4.22 to 3.80): "reply only with the
  answer" seems to read as "only the citation". It gained en-18 (it no longer adds the
  refusal line after answering, though its answer is now only `[Pasal 42 ayat 1]`) and lost
  four: en-28 refused, en-17 cited a clause and then refused, id-16 listed the legal bases
  with no citation, and en-03 cited "Pasal 19 ayat 1" (Pasal 19 has no clauses).
- **Neighbours gave the highest count so far** (0.82; the matrix's best was 0.75), but 6
  against 1 on 60 questions is p = 0.125, so by the rule it is not a detectable difference.
  It changed 39 of 70 answers. Gained: id-17 (below), en-29 (one of the five worst: it now
  cites Pasal 41 ayat (2) too, though it still leads with Pasal 33's grounds), id-25 (the
  near miss above: it now cites Pasal 55 ayat (2), on transfers inside Indonesia), id-24 (it
  now cites in brackets), en-02 (it now cites Pasal 1 by its definition numbers, which the
  check reads as Pasal 1) and en-18 (no stray refusal line). Lost: en-15, which cited "Pasal
  33 ayat 1" (Pasal 33 has no clauses). Three of the six gains (id-24, en-02, en-18) and the
  loss are the form of a reply, not which article it cites; of the other three, only id-17
  cites a clause the baseline didn't show (en-29's Pasal 41 ayat (2) and id-25's Pasal 55
  ayat (2) were in the baseline's top 5 too). The cost is context: 9.4 clauses and 385 words a
  question instead of 5 and 274, and a largest prompt plus reply of 2,553 tokens instead of
  1,923.
- **id-17** (which items a consent request must explain): with `--compare`, the same wrong
  point from the same clause, Pasal 22 ayat (4), reworded; the right clause wasn't in its
  context, so no wording of the prompt could have led to it. With `--neighbours` it is
  right: its context had Pasal 21 ayat (2), so the whole of Pasal 21 was shown, and it lists
  the seven items of Pasal 21 ayat (1) and cites that clause.
- **id-19** (whose consent for a primary-school app, and is children's data sensitive): the
  right article for the second half, Pasal 4, isn't retrieved, and neither fix brings it in.
  With `--compare` it drops the wrong Pasal 33 citation but now says the law doesn't call
  children's data sensitive, which is false in substance (Pasal 4 ayat (2) letter e lists it
  as specific data); with `--neighbours` it still cites Pasal 33, now for "children's data
  is personal data", and says the law doesn't call it sensitive "specifically". Both still
  count as a valid gold citation (Pasal 25 ayat (2), on the parents' consent), as the
  baseline did: the measure can't see the false half.

How it ran: Ollama 0.40's llama-server keeps up to 8 GB of prompt cache in memory for the
14B judge, which took the PC's committed memory past the 41 GB at which a watchdog stops the
run, on the first attempt. So retrieval ran first in its own process (with Postgres up,
saved), and the answers and grades in a second one, with the judge unloaded whenever
committed memory passed 38.5 GB and reloaded fresh for the next question (the compare grades
came from 5 loads, two of them in attempts stopped for memory; the neighbours grades from 4;
the peak was 39.2 GB). Each variant's answers came from one fresh load of the generator, as
the baseline's did. The plain `pdp-rag generate --compare` (or `--neighbours`) then re-made
each report from the cached replies, identical apart from the run ids (so the run ids in the
files are the re-made ones; the reply cache, `data/cache`, stays on this PC, and the timing
of the pre-registration rests on the commit order); `bash scripts/variants.sh compare
neighbours` runs both in one go where memory allows. The judge's reloads can move
faithfulness a little, not the measure, which is code. How much, measured later in
llm-evalkit ([judge order](https://github.com/Julminus/llm-evalkit#judge-order)): with the same
judge, a reset before each case instead of in order changed a score on 29 of 160 cases, and a
server started with `LLAMA_ARG_CACHE_RAM=0` (the prompt cache off) avoids both the memory
growth and the reloads.

## A prompt that asks for full sentences, measured

For the [answers that are only a citation](#answers-with-citations-measured), one more
opt-in flag, `pdp-rag generate --sentences`: one sentence added to the system prompt before
the refusal line, "Write the answer in full sentences that say what the law provides; a
citation on its own is not an answer." (and the same in Indonesian). Nothing else changes.

**The rule, committed before the variant existed**
([`scripts/sentences_table.py`](scripts/sentences_table.py), commit `310a8d9`, the prompt's
wording included): the measure is a full answer on each of the 60 golden questions (not a
refusal, and at least 5 words outside its square brackets), compared with the default
question by question by the exact McNemar test; valid gold citation is the guard, by the same
test. "Better" needs p < 0.05 for full answers, no loss of valid gold citations at p < 0.05,
at least 9 of the 10 unanswerable questions refused and faithfulness of at least 4.5;
anything else is a fail. The baseline is the default prompt re-run in the same session, not
the recorded file: both runs on a private Ollama 0.40.18 server with its prompt cache off
(`LLAMA_ARG_CACHE_RAM=0`), the default first, each from one fresh load of each model, with no
reloads in between (from the session's log, not recorded in the reports: the memory
watchdog never fired; the peak was 16.9 GB of RAM in use and 27.7 GB committed). The re-run default matches the recorded
[`structural-dense.json`](docs/results/generation-s22/structural-dense.json) on all 70
contexts, 69 of 70 answers (id-13 differs) and 44 of 60 valid gold citations. From
[`docs/results/sentences/`](docs/results/sentences/):

| Setup | Full answers | Gained / lost | p | Bare answers | Valid gold citation | Gained / lost | p | Golden refused | Unanswerable refused | Faithfulness | Helpfulness | No bracketed citation¹ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Default (re-run) | 48 of 60 | – | – | 6 | 44 of 60 | – | – | 6 | 10/10 | 4.74 | 4.19 | 1 |
| `--sentences` | 56 of 60 | 8 / 0 | 0.008 | 1 | 39 of 60 | 2 / 7 | 0.180 | 3 | 10/10 | 4.81 | 4.19 | 10 |

¹ Golden questions answered without a single citation in brackets; counted after reading the
answers, not part of the rule.

**By the rule it passes ("better").** It is not a free improvement:

- **It fixed five of the six bare answers.** en-20's `[Pasal 46 ayat 3]` became "Yes,
  according to [Pasal 46 ayat 3], in certain cases, the data controller must inform the
  public about a failure in data protection."; id-05's "answered by Pasal 4" became a
  sentence with its citation. id-07's `Ya, berhak [Pasal 7].` became a sentence too, but
  with its article named in prose, so it is one of the seven lost valid gold citations below.
  id-02 still answers "Prosesor Data Pribadi. [Pasal 1 nomor 5]". en-18 also lost its stray
  refusal line (the default had answered it in full and then added the refusal line, so it
  counted as refused: a gain for the measure, not a bare answer fixed).
- **Two of the eight gains are lost refusals.** en-09 and id-03 had no gold clause in their
  context, and the default rightly refused both ([refusal depends on
  retrieval](#answers-with-citations-measured)). Now en-09 says a business "cannot rely solely
  on its own legitimate interests" without consent, citing Pasal 23, which is wrong (Pasal 20
  ayat (2) lists legitimate interests as a lawful basis of their own), and id-03 now says the
  law binds someone keeping friends' numbers for personal use, also wrong (Pasal 2 ayat (2)
  exempts personal and household processing, and wasn't retrieved), with no citation. The
  measure counts a refusal as not a full answer, so these count as gains. Without them it is
  6 against 0, p = 0.031; counting only the five bare answers it fixed, 5 against 0,
  p = 0.063, which would not pass.
- **The cost is citations.** Ten answers have no citation in brackets, against one. Seven of
  them name the article in prose ("sesuai dengan Pasal 7 ayat 2 UU PDP", "as mentioned in
  Pasal 60") or not at all, and those seven are exactly the seven lost valid gold citations
  (en-08, en-25, id-04, id-07, id-08, id-09, id-29; five of them Indonesian). The checks read
  only brackets, and the prompt still asks for them, so these answers break the format even
  where the article is right. "Full sentences" seems to read as "prose". Valid gold citation
  fell from 44 to 39, 2 against 7 (gained: en-18 and en-29, which now also cites Pasal 41
  ayat (2)), p = 0.18: the guard didn't trip, but on 60 questions it can't see a loss of this
  size.
- Helpfulness didn't move (4.19 both, averaged over the answers that aren't refusals: 54 in
  the default, 57 with `--sentences`), and faithfulness rose (4.74 to 4.81), but the judge gave
  both wrong answers above (en-09, id-03) faithfulness 5 and helpfulness 4, so neither the
  averages nor the faithfulness floor guard against them; the language check fell from 60 of 60
  to 59, on id-05, whose new answer ("Ya, data kesehatan pasien termasuk data pribadi yang
  bersifat spesifik [Pasal 4 ayat 2 huruf a].") is Indonesian: a false alarm on a one-sentence
  answer, which the judge repeated (the default's answer was too short to be checked); instruction following fell from 3.76 to 3.61. The
  expectation written before the run was right about the bare answers (6 to 1; expected 0 to
  2) and wrong about the rest (valid gold citation moved by 5, expected at most 3;
  helpfulness was expected to rise).

So the default stays as it is, as the rule said it would whatever the verdict (the gate's
recordings depend on it, and a pass makes the variant a candidate, to be confirmed on new
questions). Read with its answers, this wording isn't a candidate yet: the next one would ask
for full sentences that each keep their bracketed citation, which is a new prompt and needs
its own pre-registered test on questions written before any answers are read.

Re-run it with `OLLAMA_HOST=http://127.0.0.1:11435 OUT=docs/results/sentences
CACHE=data/cache/s24d bash scripts/variants.sh default sentences` (a server started as above),
then `uv run python scripts/sentences_table.py`.

## Both, on 40 new questions, measured

Each of the two sections above ended the same way: neighbour context (49 against 44 of 60,
not significant) and a full-sentences prompt that keeps its bracketed citations each needed
questions written before any answers were read. These are
[`data/golden/heldout.yaml`](data/golden/heldout.yaml): 40 new questions, 20 Indonesian and
20 English, in the golden set's schema. They are not paraphrases of the 60, and they lean on
what the 60 leave out: 18 of the 19 articles that no golden question used (all but Pasal 61, a
delegation to a regulation). Claude wrote them, and no lawyer or native speaker has reviewed
them. A fresh Claude reviewer, given only the file and the loaded law, checked every gold
citation. It found every first gold clause right and no paraphrase of the 60. On its notes,
six questions gained a gold clause, two support quotes were extended to the words that
answer, and four questions were reworded (the file's header lists them).

The new prompt is an opt-in flag, `pdp-rag generate --cited-sentences`. It adds one sentence
where `--sentences` adds its own: "Write the answer in full sentences that say what the law
provides, and end each sentence with the label of the excerpt that supports it in square
brackets, like [Pasal 20 ayat 2]; a citation on its own is not an answer, and an article named
without square brackets is not a citation." The Indonesian version says the same.

**The rule, committed with the questions and the wording before any model saw them**
([`scripts/heldout_table.py`](scripts/heldout_table.py), commit `132480f`):

- **The setup** is the matrix's pick: clause/dense with the reranker. S24b and S24d used the
  project's default, which has no reranker. Three runs ran in one session, in this order:
  default, `--neighbours`, `--cited-sentences`. They ran on the private Ollama server with
  its prompt cache off, each run from fresh loads. A prompt that an earlier run had already
  sent was answered from the reply cache: id-11's context had no clause from a longer
  article, so `--neighbours` sent the default's exact prompt and reused its reply and grade
  (identical at temperature 0). The same 10 unanswerable questions as before served only for
  the refusal floor.
- **A, neighbours against default.** The measure is valid gold citation, by the exact McNemar
  test. The floors are the same as before: at least 9 of 10 unanswerable questions refused,
  and faithfulness of at least 4.5.
- **B, cited-sentences against default.** The measure is full answers (S24d's measure). It has
  two guards. First, no loss of valid gold citation at p < 0.05. Second, at most 2 more
  answers without a bracketed citation than the default. That guard is a count, not a test:
  on 40 questions only 9 to 0 would show S24d's 1 to 10.
- Two tests, each at 0.05. The code's default doesn't change in this session whatever the
  verdicts.

From [`docs/results/heldout/`](docs/results/heldout/):

| Run | Valid gold citation | Gained / lost | p | Full answers | Gained / lost | p | Bare | Golden refused | No bracketed citation | Citation precision | Unanswerable refused | Faithfulness | Helpfulness | Clauses / words shown¹ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Default (the pick) | 29 of 40 | – | – | 32 of 40 | – | – | 0 | 8 | 1 | 0.919 | 10/10 | 4.78 | 4.19 | 5 / 300 |
| `--neighbours` | 30 of 40 | 3 / 2 | 1.0 | 31 of 40 | 2 / 3 | 1.0 | 1 | 8 | 1 | 0.952 | 10/10 | 4.81 | 4.22 | 9.5 / 423 |
| `--cited-sentences` | 31 of 40 | 3 / 1 | 0.625 | 36 of 40 | 4 / 0 | 0.125 | 0 | 4 | 1 | 0.871 | 10/10 | 4.83 | 4.19 | 5 / 300 |

¹ Means over all 50 questions, the unanswerable ones included, as in S24b.

**Both verdicts are "no detectable difference".** Neither variant is recommended, and the
default stays as it is.

- **Neighbours didn't repeat S24b's gain.** It got 30 against 29, gaining and losing about as
  many questions (3 against 2), where S24b had 6 against 1. S24b ran without the reranker,
  so this can't tell the new questions apart from the new setup. It gained en-05 and en-11, which
  the default refused with the gold clause in its context. It also gained id-15. There the
  default cited Pasal 71 ayat (4), the general substitute prison term, though Pasal 72
  ayat (1), the corporation's, was ranked first in its own context. It lost en-03 and id-09,
  both refused with the gold clause shown. Its one new bare answer, id-12 ("Ya, dapat
  berdasarkan [Pasal 62 ayat 1]."), is the third of its three lost full answers. The extra
  context cost 9.5 clauses and 423 words a question, against 5 and 300.
- **Cited-sentences mostly kept its brackets.** Only id-08 named its article in prose
  ("sebagaimana diamanatkan pada Pasal 45"); `--sentences` had seven answers on the 60 that named the article in prose or not at all.
  The count of answers without a bracketed citation stayed at 1, but not on the same
  question. The default's was id-19. Under `--cited-sentences`, id-19 got its bracket by
  citing `[Pasal 13]`, which was not in its context and has nothing to do with the question
  (the judge scored it 1 on every dimension). Citation precision fell from 0.919 to 0.871:
  more of the articles it cites aren't gold. Valid gold citation rose by 2: it gained en-05,
  en-11 and id-15, and lost id-08.
- **It had no bare answers to fix.** The default gave none here, against 6 of 60 before, so
  full answers could only move through refusals. Of the four gains, two are right answers
  the default had refused (en-05, en-11). The other two are correct refusals turned into
  wrong answers, as with `--sentences` in S24d. id-03's gold, Pasal 28, wasn't retrieved, and
  the answer now cites the data-portability clause, Pasal 13 ayat (2). id-11's Pasal 52 wasn't
  retrieved either. The answer now says a processor must keep data confidential and cites
  Pasal 36, which binds the controller. The conclusion is right, by Pasal 52, but the cited
  clause doesn't support it. The judge gave these two answers faithfulness 5 and 4. Counting
  only the right gains, it is 2 against 0.
- **The pick on questions it wasn't chosen on:** 29 of 40 (0.725), against 45 of 60 (0.75) on
  the 60 it was chosen on. That is no visible drop, though 40 questions can't show a small
  one. A gold clause was in the top 5 for 36 of the 40.

**Three failures shared by all three runs**, which no prompt here fixed:

- **Refusals with the gold clause in context.** The default refused 5 such questions. id-02,
  id-16 and en-13 were refused in every run, the last two with the gold article ranked first
  (Pasal 75 and Pasal 60).
- **Pasal 1 cited by its definition number.** en-18 asks what an international organisation
  is, and every run cites `[Pasal 10]`, definition 10 of Pasal 1. Pasal 10 exists, so the
  citation counts as valid but not gold. en-02 did the same in S24b. (An opt-in reading of
  the check, added later, [counts en-18's `[Pasal 10]` as Pasal 1](#pasal-1-cited-by-its-definition-number-read-as-pasal-1);
  en-02's S24b citations, `[Pasal 1 ayat 7]` and `[Pasal 1 nomor 7]`, are another form it
  doesn't touch. The numbers here are as recorded.)
- **A switch into Chinese.** On id-19 the model switched to Chinese mid-sentence in all three
  answers. The language check passed all three; only the judge's lower scores show it.

**Against the expectation written before the run:** neighbours was expected to lead by a few
questions and led by 1. Cited-sentences was expected to fix most bare answers, but there were
none to fix. It was expected to keep its brackets, and it did.

**How it ran.** The first attempt was stopped by the memory watchdog at 40.9 GB committed. The
generate process held the reranker's torch, about 4.5 GB committed even after freeing the
model, while the 14B judge loaded. By rule 3 all replies from that attempt were thrown away.
While diagnosing, the first four default answers of the stopped attempt were read; the rule
had already been committed.

The fix was `5f30f07`. The reranker's scores are now cached on disk and the model loads only
on a miss. [`scripts/rerank_cache.py`](scripts/rerank_cache.py) fills the cache in a process
of its own, so the generate runs never load torch; `variants.sh` runs it first when
`RERANK=1`. The second attempt ran all three runs without a stop. Sampled every 10 s, it stayed
at or under the session's peak of 19.3 GB RAM and 37.5 GB committed, and showed 34.8 GB
committed with the judge loaded.

Re-run it with `OLLAMA_HOST=http://127.0.0.1:11435 OLLAMA_URL=http://127.0.0.1:11435 RERANK=1
OUT=docs/results/heldout CACHE=data/cache/s24f GOLDEN=data/golden/heldout.yaml bash
scripts/variants.sh default neighbours cited-sentences` (a server started as above), then
`uv run python scripts/heldout_table.py`.

## A BM25 weight, chosen on the 60 and tested on the 40

The hybrid fuses dense and BM25 rankings with equal weight, and on clause chunks that costs
hit@3 (0.83 to 0.65), mostly on English questions, which BM25 can't match against
Indonesian text. A reading from the saved matrix (What's next 2) suggested weighting BM25 by
the question's language. This tests the general form: a BM25 weight `w` in the fusion,
`score = 1 / (60 + dense rank) + w / (60 + BM25 rank)`, chosen on the 60 golden questions and
tested on the 40 held-out ones. It is retrieval only: no generator, no judge. The weight is
an opt-in flag, `pdp-rag evaluate --bm25-weight` (default 1, the hybrid as before; at 0 the
hybrid ranks exactly as dense).

**The rule, committed before any retrieval on the 40 for it**
([`scripts/bm25_weight.py`](scripts/bm25_weight.py), commit `51c9398`):

- **The grid** is `w` = 0, 0.25, 0.5, 0.75 and 1, on clause chunks, without the reranker and
  with it, each setting on its own.
- **The choice, on the 60:** the weight with the best hit@3; a tie goes to the lower weight.
  A weight per language (each question's labelled language) was the secondary choice, by
  the same rule on the 30 English and the 30 Indonesian questions alone.
- **The tests, on the 40:** each chosen setup against dense and against the plain hybrid
  (`w` = 1), on hit@3, by the exact McNemar test. A setup whose weights are all 0 *is* dense,
  so it isn't tested against dense.
- **The decision:** an answer-level test only if a weight above 0 beats dense on the 40 at
  p < 0.0125 (0.05 split over up to four tests). The tests against the plain hybrid decide
  nothing, because its loss on English questions was already known.
- **What the 40 had already been used for.** S24f answered them once with clause/dense and
  the reranker, so that setup's top 5 on the 40 was known when the rule was written. No BM25
  or hybrid ranking had been computed on them, and the weight is chosen on the 60 alone, so
  nothing seen on the 40 could steer it. After this test, though, the 40 are no longer fresh
  for retrieval.

**The choice: weight 0, which is dense, in every setup.** First, a check: on the 60, `w` = 1
and `w` = 0 reproduced the matrix's clause hybrid and dense cells question by question, in
both settings. hit@3 on clause chunks, from
[`docs/results/bm25-weight/`](docs/results/bm25-weight/):

| BM25 weight | 60, no reranker (en / id) | 60, reranker (en / id) | 40, no reranker: hit@3, hit@5, MRR | 40, reranker: hit@3, hit@5, MRR |
|---|---|---|---|---|
| **0 (dense)** | **50** (25 / 25) | **53** (27 / 26) | **33**, 36, 0.76 | **34**, 37, 0.85 |
| 0.25 | 49 (24 / 25) | **53** (27 / 26) | 29, 34, 0.61 | 33, 37, 0.83 |
| 0.5 | 44 (20 / 24) | 52 (26 / 26) | 24, 30, 0.52 | 33, 35, 0.81 |
| 0.75 | 43 (19 / 24) | 50 (24 / 26) | 22, 29, 0.53 | 32, 34, 0.78 |
| 1 (plain hybrid) | 39 (17 / 22) | 50 (24 / 26) | 22, 28, 0.51 | 32, 34, 0.78 |

Counts of questions with a gold article in the top 3 (top 5 for hit@5), out of 60 or 40.

- **On the 60, without the reranker, hit@3 falls as BM25's weight rises,** in English and in
  Indonesian. With the reranker, 0 and 0.25 tie at 53, and the tie goes to 0; the Indonesian
  questions stay at 26 of 30 at every weight. Each language alone also chose 0 (every one of these
  choices but English without the reranker by the tie rule), so the per-language weight is
  dense too. BM25 doesn't
  help even the Indonesian questions on
  clause chunks: without the reranker, 25 of 30 at 0 and at 0.25, 22 at 1.
- **Since the 60 chose dense, there was no test against dense on the 40, and no
  answer-level test.** Against the
  plain hybrid, the chosen weight (dense) gets 33 against 22 without the reranker (12
  questions against 1, p = 0.0034), and 34 against 32 with it (3 against 1, p = 0.625). That
  is the known English loss again, this time on new questions: without the reranker the
  plain hybrid finds 9 of the 20 English ones (dense: 17). The reranker recovers most of it, as on the 60.
- **Exploratory, not a test:** the 40 would have chosen 0 too, in both settings, and every
  weight above 0 is behind dense on hit@3 and MRR (with the reranker, 0.25 ties it on
  hit@5). Dense with the reranker gave the same top 5 on all 40 questions as the S24f
  answers' contexts.
- **The default doesn't change, and couldn't have from this.** `generate` keeps dense, and
  `--bm25-weight` defaults to 1, so every recorded result stays as it was. A retrieval result
  alone can't change the answer default, which was chosen on answers.
- **What this leaves open.** The grid is coarse at its low end. Under rank fusion, BM25's
  first result adds 0.25 / 61 at `w` = 0.25, about as much as the gap between 1st and 21st place
  in the dense ranking, so a much smaller weight, such as 0.02, is untested. Only clause
  chunks were tested. On 512-word windows, without the reranker, the plain hybrid led dense
  on the 60 (0.87 against 0.80; 10 questions against 6, p = 0.45; Indonesian 28 against 25,
  5 against 2); with the reranker the two tie on hit@3 (54 of 60, no question differs).
  Both are now [measured](#bm25-weights-below-025-and-on-512-word-windows).

Re-run it with the commands in [`scripts/bm25_weight.py`](scripts/bm25_weight.py)'s
docstring (Postgres with the index, the reranker extra, about 15 s a run once the query
embeddings are cached).

## BM25 weights below 0.25, and on 512-word windows

The BM25 weight test above left two things open: weights much smaller than 0.25, and
512-word windows, where the plain hybrid had led dense on the 60. This tests both, by the
same design: retrieval only, the weight chosen on the 60, tested against dense on the 40.
As it turned out, the 40 could not have shown a gain big enough to pass (see the last
bullets).

**The rule, pushed before any of these runs**
([`docs/prereg-s24m-bm25-low-weight.md`](docs/prereg-s24m-bm25-low-weight.md), commit
`0defe0b`, its CI run created 19:10:22Z; the first run started at 02:12:39 by the PC's clock,
about 19:14:01Z, as the PC's clock ran 82 s behind api.github.com's when checked at 19:31Z
that night; analysis code [`scripts/bm25_low_weight.py`](scripts/bm25_low_weight.py),
commit `1433be5`; the choice on the 60 committed and pushed in `2abd62f`, its CI run created
19:20:25Z, before the first run on the 40 started at 02:19:08 by the PC's clock, about
19:20:30Z):

- **The grid** is `w` = 0, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.5, 0.75 and 1, on clause
  chunks and on 512-word windows, each without the reranker and with it: four cells. For
  clauses, 0.25 and up repeat S24h and can't win, so that family is the weights below 0.25.
- **The choice, on the 60:** the weight with the best hit@3, a tie going to the lower
  weight; as a secondary, the same rule on the 30 Indonesian questions alone.
- **The tests, on the 40:** the chosen weight against dense on all 40, and the Indonesian
  weight against dense on the 20 Indonesian ones, by the exact McNemar test. Eight tests,
  so each is read at p < 0.00625 (at least 9 to 0, or 12 to 1). A chosen weight of 0 is
  dense, so it isn't tested.
- **What the 40 had already been used for.** S24h's clause results on them were known, so
  the clause family isn't fresh there; no ranking of 512-word windows had been computed on
  them.

**First, a check:** on the 60, every run's dense cell and its hybrid at `w` = 0 gave the
matrix's dense cells, 512-word hybrid at `w` = 1 gave the matrix's, and the clause hybrid at
0.25 to 1 gave S24h's, question by question, in both settings.

**The choice and the tests.** hit@3 on the 60 (English / Indonesian) and on the 40, from
[`docs/results/bm25-low-weight/`](docs/results/bm25-low-weight/) (`selection.json`,
`summary.json`):

| BM25 weight | clause, 60 | clause, 40 | 512 words, 60 | 512 words, 40 |
|---|---|---|---|---|
| 0 (dense) | 50 (25 / 25) | 33 | 48 (23 / 25) | 36 |
| 0.02 | 51 (25 / 26) | 33 | 48 (23 / 25) | 36 |
| 0.05 | 51 (25 / 26) | 34 | 48 (23 / 25) | 36 |
| 0.1 | **52** (26 / 26) | 33 | 48 (23 / 25) | 36 |
| 0.15 | 51 (25 / 26) | 31 | 50 (24 / 26) | 36 |
| 0.2 | 49 (24 / 25) | 29 | 51 (24 / 27) | 37 |
| 0.25 | 49 (24 / 25) | 29 | 51 (24 / 27) | 38 |
| 0.5 | 44 (20 / 24) | 24 | 55 (26 / 29) | 38 |
| 0.75 | 43 (19 / 24) | 22 | **56** (27 / 29) | 36 |
| 1 (plain hybrid) | 39 (17 / 22) | 22 | 52 (24 / 28) | 35 |

Without the reranker. Counts of questions with a gold article in the top 3, out of 60 or
40. Compare rows within a column, not across chunkings: three of the 11 windows of 512
words hold about a quarter of the law, so a random ranking finds a gold article in the top 3
for about 0.37 of the 60, against 0.06 for clauses. With the reranker, every weight gave
53 of 60 on clauses up to 0.25 (34 of 40 up to 0.2), and 54 of 60 and 37 of 40 on 512-word
windows at every weight.

- **Clause chunks, without the reranker:** the 60 chose 0.1 (52 against dense's 50). On the
  40 it ties dense, 33 and 33 (2 questions against 2, p = 1.0), with a lower MRR (0.70
  against 0.76). The Indonesian questions chose 0.02 (26 against 25 of 30); on the 20
  Indonesian held-out ones it finds a gold article in the top 3 for the same 16 as dense.
- **512-word windows, without the reranker:** the 60 chose 0.75 (56 against 48, an 8-question
  lead). On the 40 it ties dense, 36 and 36 (2 against 2, p = 1.0; all four are English
  questions), with a lower MRR (0.72 against 0.78). The Indonesian questions chose 0.5 (29
  against 25 of 30); on the 20 Indonesian held-out ones every weight finds 18, and no question
  differs from dense.
- **With the reranker,** the 60 chose 0 in both chunkings, by the tie rule (53 from 0 to
  0.25 on clauses, 54 at every weight on windows), so there was no test. On 512-word
  windows the reranker reads all 11 windows whatever the weight, so the weight can matter
  only through tied reranker scores: one question of the 60 (id-18, at rank 5) and none of
  the 40 differ across weights.
- **Registered decision: no answer-level test.** None of the four tests that ran has a
  single question more on one side. `--bm25-weight` keeps its default of 1, and `generate`
  keeps clause/dense.
- **No outcome could have passed, and the prereg missed it.** A weight gains only on
  questions dense misses, and dense misses few of the 40: 7 on clauses (6 with the
  reranker), 4 on 512-word windows (3 with it), and, without the reranker, 4 and 2 of the 20
  Indonesian ones. With the correction for eight tests a pass needed at least 9 to 0, more
  than dense missed in any cell (7 to 0 gives p = 0.016; without the correction it would
  have passed), so no outcome could have passed; the observed 2 against 2 would have failed
  at any level. For clauses this could have been seen when the rule was written, since
  S24h's dense scores on the 40 (33 and 34) were known; the prereg's power note covered the
  windows and the 9-to-0 floor, not the clauses' 7 misses. What the 40 do show is the size
  of what's left: the chosen weights gained 2 questions and lost 2.
- **Exploratory, not a test:** the 40 would have chosen 0.05 on clauses (34) and 0.25 on
  512-word windows (38). On the 60, the chosen 0.75 on windows was 10 questions against 2 for
  dense (p = 0.039 uncorrected, the best of ten weights picked on those same questions).
  On the 40 it was 2 against 2: it fixed 2 of dense's 4 misses and broke 2 of its 36 hits.
  The earlier reading that BM25 may help Indonesian questions on 512-word windows (5 against
  2 on the 60) couldn't be tested here: dense already finds 18 of the 20 Indonesian held-out
  questions, and every weight finds the same 18.
- **Expectation, written in the prereg before the runs:** clauses would choose 0.1 or less
  by at most one question (it chose 0.1, by two; 0 with the reranker); windows without the
  reranker would choose 0.5 or more (0.75) and beat dense by 1 to 4 on the 40 (it was 0);
  windows with the reranker would tie at every weight and choose 0 (they did); the
  Indonesian weights would be the same or lower and not significant (they were).
- hit@5, clause-level hit@3 and every weight's hit@3 by language on the 40 are in
  `summary.json`. Besides MRR, these move against a chosen weight: hit@5 on windows (0.75:
  38 of 40 against dense's 39; the Indonesian 0.5: 18 of 20 against 19, counted from
  `heldout-w0.5.json` and `heldout-w0.json`), and at 0.1 on
  clauses the Indonesian questions' hit@3 (15 of 20 against 16, offset by the English 18
  against 17).

Re-run it with the commands in [`scripts/bm25_low_weight.py`](scripts/bm25_low_weight.py)'s
docstring (Postgres with the index and the reranker extra; about 30 s a run). The query
embeddings came from this PC's caches, `data/cache` and `data/cache/s24f`, which aren't in
the repo: from a fresh clone, Ollama with bge-m3 embeds the 100 questions on the first runs.

## Pasal 1 cited by its definition number, read as Pasal 1

Pasal 1 is the definitions article: 11 numbered definitions, no clauses. Some answers cite
definition N as if it were an article, `[Pasal 10]` for definition 10 (Organisasi
Internasional). The check reads that as Pasal 10, which exists, so the citation is valid but
not grounded, and not gold. This is a deterministic reading of the citation, scored on the
saved answers. No model ran.

**The rule, committed before any saved answer was scored with it**
([`docs/prereg-s24i-definition-citations.md`](docs/prereg-s24i-definition-citations.md),
commit `a8291d9`): a bracketed `Pasal N` with no clause, 2 ≤ N ≤ 11, is read as Pasal 1 when
Pasal 1 was in the context the model was shown and Pasal N wasn't. A Pasal N the model was
shown is never changed. The rule reads no gold and no question. It is opt-in
(`pdp-rag generate --definition-citations`, or `generate.check(..., definitions=11)`), so every
recorded number stays as it was. How blind it was: the 11 answers below were found (by
reading the saved answers) before the rule was written, and three of the four questions ask
for a definition, so the direction was close to certain; their gold was not looked up, except
en-18's, which the README already gave.

**How often.** Of the 1,760 saved answers (26 runs: S21, the 18 S22 cells, the four S24b and
S24d runs, the three S24f held-out runs), 11 meet the rule, on 4 questions: en-02
(`[Pasal 7]`, two 256-word-window runs), en-03 (`[Pasal 5]`, one), id-02
(`Prosesor Data Pribadi [Pasal 5]`, five window runs) and held-out en-18 (`[Pasal 10]`, all
three runs). Eight of the 11 are on windows, where the first windows (labelled `Pasal 1`
and `Pasal 1-4`) hold the definitions; no clause-chunk run on the 60 has it. The rule can't
read definitions 2 to 4 while a `Pasal 1-4` window is shown (Pasal N is then in the
context): fixed-512 dense's en-03 cites `[Pasal 4]` for the controller and stays Pasal 4.
The commoner form of the same failure, `[Pasal 1 ayat N]` (34 of the 1,760 answers, on en-01,
en-02, id-01 and id-02), is scored invalid, since Pasal 1 has no clauses, and the rule
doesn't touch it. It is why the clause/dense runs miss en-02 (`[Pasal 1 ayat 7]`). A second
rule, [below](#pasal-1-cited-with-its-definition-number-as-a-clause-read-as-pasal-1), reads
that form.

**Results** ([`scripts/definition_citations.py`](scripts/definition_citations.py) →
[`docs/results/definition-citations.json`](docs/results/definition-citations.json)). With the
rule off, the check reproduces every recorded row. With it on, all 11 answers go from not
counted to a valid gold citation; none is lost, and no citation the rule changed was a gold
article before. That is 1 question against 0 in each of the 11 runs (exact McNemar p = 1.0),
so, as registered, no run shows a detectable difference; the result is the count.

| Run | Valid gold citation, as recorded → read | Question |
|---|---|---|
| 256-word windows, dense + reranker | 41 → 42 of 60 | en-02 |
| 256-word windows, hybrid + reranker | 41 → 42 of 60 | en-02 |
| 256-word windows, dense | 37 → 38 of 60 | en-03 |
| 256-word windows, hybrid | 25 → 26 of 60 | id-02 |
| 512-word windows, BM25 / dense / hybrid + reranker | 30 → 31, 31 → 32, 31 → 32 of 60 | id-02 |
| 512-word windows, hybrid | 33 → 34 of 60 | id-02 |
| Held-out default / neighbours / cited-sentences | 29 → 30, 30 → 31, 31 → 32 of 40 | en-18 |

**What it changes, and what it doesn't:**

- **No conclusion already reported flips, though some counts move by one.** The matrix's
  best cell, clauses with dense and the reranker (45 of 60), has no such answer, but the
  window cells it is compared with gain one: against 256-word windows with the reranker it
  would be 8 against 5 (p = 0.58, reported 8 against 4, p = 0.39), against 512-word hybrid
  16 against 5 (p = 0.027, reported 0.017), and plain clause/dense still beats all six
  512-word cells with p ≤ 0.041 (reported ≤ 0.027). The window rows of the matrix rise by up
  to 0.02. The three held-out runs gain the same question, so S24f's comparisons between
  them keep their counts.
- **"Grounded" is loose for a read citation.** It means some chunk holding part of Pasal 1
  was shown, not definition N itself (a 256-word `Pasal 1-4` window holds only definitions
  10 and 11). And Pasal 5 to 11 are real articles (data subjects' rights): a Pasal 7 cited
  from memory, not shown, would be read as Pasal 1 whenever Pasal 1 was shown. The guard
  counts that only when Pasal N was gold; in these answers it never was.
- **Only a single bare article is read.** Not one inside a range (`[Pasal 5-7]`), and not an
  N the same answer also cites with a clause (`[Pasal 5 ayat 1]` shows the article is meant).
  The first version read each article of a range on its own, beyond the registered rule
  (with Pasal 1 and 6 shown and gold 5 and 7, that would turn a right citation wrong); it was
  corrected after review, back to the rule. No number changes: the saved answers have 4
  bracketed ranges (en-16 `[Pasal 35-41]` twice, en-21 `[Pasal 48-49]`, en-18
  `[Pasal 40-48]`), none within 2 to 11, and none cites an N from 2 to 11 both bare and with
  a clause. The results file came out byte-identical.
- **It credits the article, not the answer.** en-02's answer is only `[Pasal 7]` (the judge
  gave it helpfulness 1), id-02's is the term and a citation, and en-03 describes a
  controller (definition 4) while citing definition 5. Pasal 1 holds all of them, and the
  check is article-level.
- **It reads the check, not the model.** The model still writes `[Pasal 10]`. A prompt that
  asks for `[Pasal 1]` on a definition would fix the answer itself, but needs a new run, and
  is untested.

Re-run it with `uv run python scripts/definition_citations.py` (no Postgres, no models).

## Pasal 1 cited with its definition number as a clause, read as Pasal 1

The commoner form of the same failure cites definition N as a clause: `[Pasal 1 ayat 7]` for
definition 7. Every golden question about a definition has the whole of Pasal 1 as its gold
(`{pasal: 1, ayat: null}`), and the check is article-level for gold but clause-level for
validity, so such a citation names the gold article but is invalid (Pasal 1 has no clauses),
and the answer doesn't count as a valid gold citation. Again a reading of the check, scored on
the saved answers; no model ran.

**The rule, pushed before the code and results commits**
([`docs/prereg-s24j-definition-clauses.md`](docs/prereg-s24j-definition-clauses.md), commit
`93078b1`, its CI run created 04:52:49Z; git proves the order of the commits and pushes, not
when scoring was first run): `Pasal 1 ayat N`, 1 ≤ N ≤ 11, is read as Pasal 1 when definition N was shown,
that is, when the start of its line in the law ("10. Organisasi Internasional adalah") is in
the text of a chunk the model was shown. That is how windows holding only some definitions
work: a 256-word window labelled `Pasal 1` holds definitions 1 to 9, and `Pasal 1-4` holds 10
and 11. The start of a definition line appears nowhere else in the law, so other articles'
numbered points don't count. It is a flag of its own, `pdp-rag generate --definition-clauses`
(`generate.check(..., definition_starts=...)`), off by default, separate from S24i's
`--definition-citations` so that S24i's results stay exactly reproducible. For saved answers,
the shown text is rebuilt from each row's labels by chunking the law again; each label names
one chunk. How blind it was: the 34 answers were counted (in S24i's review) before the rule
was written, the gold of all four questions is Pasal 1, and all four ask for a definition, so
the result is a count, not a test.

**Results** ([`scripts/definition_clauses.py`](scripts/definition_clauses.py) →
[`docs/results/definition-clauses.json`](docs/results/definition-clauses.json)). With the
rule off, the check reproduces every recorded row. With it on, all 34 answers change, in 19
of the 26 runs; definition N was shown in every one, and all 34 go from not counted to a valid
gold citation, none lost. No run gains more than 3 (3 against 0 is p = 0.25), so, as
registered, no run shows a detectable difference. The held-out runs have none. **Five of the
34 cite the wrong definition:** id-01 asks for Subjek Data Pribadi (definition 6), and five
answers quote that definition but cite it as `ayat 5` (three 256-word runs with the reranker),
`ayat 7` (512-word hybrid) or `ayat 3` (clause hybrid). The gold is the whole of Pasal 1, so
they count. The other 29 cite the asked definition (three en-02 answers also cite neighbouring
ones). Read strictly, the gains are 29.

| Runs | Valid gold citation, recorded → read (→ with S24i's rule too) | Questions |
|---|---|---|
| Clauses: dense + reranker (the pick) / dense / hybrid + reranker / hybrid | 45 → 47, 44 → 46, 42 → 44, 34 → 36 of 60 | en-01, en-02 (hybrid: id-01, en-02) |
| S21, S24b compare, S24d default and sentences (clause/dense) | 43 → 45, 41 → 43, 44 → 46, 39 → 41 | en-01, en-02 |
| S24b neighbours | 49 → 50 | en-01 |
| 256-word windows: BM25 + reranker / dense + reranker / dense / hybrid + reranker / hybrid | 37 → 40, 41 → 43 (→ 44), 37 → 39 (→ 40), 41 → 43 (→ 44), 25 → 28 (→ 29) | 2 or 3 of en-01, en-02, id-01, id-02 |
| 512-word windows: BM25 + reranker / dense + reranker / dense / hybrid + reranker / hybrid | 30 → 31 (→ 32), 31 → 32 (→ 33), 28 → 29, 31 → 32 (→ 33), 33 → 34 (→ 35) | en-01 (hybrid: id-01) |

**What moves** (exploratory; the counts were seen before these were computed):

- **The pick stays the pick.** Clause/dense with the reranker gains 2, to 47 of 60, still the
  best cell; plain clause/dense gains the same 2 (46), so their comparison is unchanged (5
  against 4). Against 256-word windows with dense or hybrid and the reranker it stays 8
  against 4 (with S24i's rule too, 7 against 4, p = 0.55); against BM25 with the reranker it
  goes from 12 against 4 (p = 0.077) to 11 against 4 (p = 0.12).
- **The pick's lead over the 512-word cells grows.** Against 512-word hybrid, 17 against 4
  (p = 0.007; recorded 17 against 5, p = 0.017; with S24i's rule too, 16 against 4,
  p = 0.012); plain clause/dense beats all six 512-word cells with p ≤ 0.012 (recorded
  ≤ 0.027; with both rules ≤ 0.019).
- **These counts include the 5 wrong-number id-01 answers.** Read strictly (29 gains), the
  pick's leads only widen: against 256-word BM25 with the reranker it stays 12 against 4
  (p = 0.077; the 11 against 4 above comes entirely from id-01's `[Pasal 1 ayat 5]`), against
  256-word dense or hybrid with the reranker it is 9 against 4 (p = 0.27), and against
  512-word hybrid 18 against 4 (p = 0.004).
- **S24b's neighbours gain shrinks by one.** Neighbours against the clause/dense baseline was
  6 against 1 (p = 0.125); read this way it is 5 against 1 (p = 0.22), because en-02, one of
  its gains (`[Pasal 1 nomor 7]`, already read as Pasal 1), was the baseline's
  `[Pasal 1 ayat 7]`. Its verdict (no detectable difference) stands. S24d's sentences against
  default stays 2 against 7.
- **It reads the check, not the model.** The model still writes `ayat` for a numbered
  definition; a prompt that says definitions are cited as `[Pasal 1]` would need a new run.

Re-run it with `uv run python scripts/definition_clauses.py` (no Postgres, no models).

## A prompt that asks for `[Pasal 1]` on a definition, measured

The two sections above change how the check *reads* a definition cited by its number. This
one asks the model to write it differently. An opt-in flag, `pdp-rag generate
--cite-pasal-1`, adds one sentence to the system prompt before the refusal line: "Cite a
definition from the excerpt labelled [Pasal 1] as [Pasal 1] alone, without the definition's
number: not [Pasal 1 ayat N] or [Pasal N]." (and the same in Indonesian, Claude's wording, not
checked by a native speaker). It goes to every question; the model isn't told which ask for a
definition.

**The rule, pushed before any model ran**
([`docs/prereg-s24k-pasal-1-prompt.md`](docs/prereg-s24k-pasal-1-prompt.md), commit
`e8b8d75`, its CI run created 14:46:58Z; the first model load was at 21:48:45 by the PC's
clock, which ran 77 s behind api.github.com's that night, so about 14:50:02Z):

- **The setup** is the project's default retrieval (clause chunks, dense, no reranker, k = 5),
  on the 60 and on the 40 held-out questions, the default prompt first and then the variant
  in each set, on the private Ollama server with its prompt cache off, each run from fresh
  loads. The baseline is the default re-run in the same session.
- **The primary measure** is valid gold citation, scored as recorded (neither S24i's nor
  S24j's reading), on the 8 questions whose gold includes Pasal 1: id-01, id-02, en-01, en-02,
  en-03, ho-id-19, ho-en-01, ho-en-18. Both sets pooled, by the exact McNemar test.
- **The guard** is the same measure on the other 92 questions; the floors are 9 of 10
  unanswerable questions refused and faithfulness of at least 4.5, in each set.
- **Known before the run:** on 8 pairs only 6 against 0 or better reaches p < 0.05, and the
  last run of this setup on the 60 already had 3 of its 5 right (the 40 had never been run
  this way), so a pass was very unlikely and the result would mostly be the count. The code's
  default doesn't change in this session whatever the verdict. (One slip in the
  pre-registration's power note, which isn't part of the rule: on the guard's 92 pairs, 8
  against 1 also reaches p < 0.05, at 0.039.)

From [`docs/results/pasal-1-prompt/`](docs/results/pasal-1-prompt/)
([`summary.json`](docs/results/pasal-1-prompt/summary.json)). The last three columns were
reported but not part of the rule:

| Set | Run | Valid gold citation | Only this / only default | p | Unanswerable refused | Faithfulness | Helpfulness | Exact `[Pasal 1]` | `[Pasal 1 ayat N]` | Golden refused | Citation precision |
|---|---|---|---|---|---|---|---|---|---|---|---|
| The 60 | default | 44 of 60 | – | – | 10/10 | 4.74 | 4.19 | none | en-01, en-02 | 6 | 0.862 |
| The 60 | `--cite-pasal-1` | 43 of 60 | 1 / 2 | 1.0 | 10/10 | 4.80 | 4.13 | en-01, id-01 | en-02 | 5 | 0.818 |
| The 40 | default | 29 of 40 | – | – | 10/10 | 4.84 | 4.16 | none | ho-en-18 | 8 | 0.983 |
| The 40 | `--cite-pasal-1` | 31 of 40 | 3 / 1 | 0.625 | 10/10 | 4.91 | 4.30 | none | none | 7 | 0.924 |

**The registered verdict is "no detectable difference".** On the 8 questions the prompt
gained 2 and lost none (p = 0.5); on the other 92 it gained 2 and lost 3 (p = 1.0); no floor
was missed. The flag stays opt-in and is not recommended. Read with the answers, it did what
it asked only in part:

- **The form moved in two answers, not in the two it was written for.** Exact `[Pasal 1]`
  went from no answer to two (en-01, id-01), and `[Pasal 1 ayat N]` from three answers to one.
  But en-02 still cites `[Pasal 1 ayat 7]` (with `ayat 1`, `ayat 8` and a `[Pasal 19 ayat 1]`
  that doesn't exist), ho-en-18 moved from `[Pasal 1 ayat 10]` to `[Pasal 10]`, the other
  form the sentence names (still not counted), and id-02 kept `[Pasal 1 nomor 5]`.
- **Neither gain on the 8 is a clean fix.** en-01's default cited `[Pasal 1 ayat 1]` after a
  full sentence; with the prompt the whole answer is `[Pasal 1]`: the asked-for form, a valid
  gold citation, and no answer at all (the judge gave it helpfulness 1). ho-id-19 switched
  into Chinese mid-sentence in both runs (as ho-id-19 did in all three S24f runs); the
  default's citation was `[定义第9条]`, which the check can't read, and the variant's is
  `[Pasal 1 nomor 9]`, a form the prompt didn't ask for, which the check reads as Pasal 1.
  That one is a side effect, not the instruction working.
- **"Alone" may invite bare answers.** en-13, not a definition question, also became a bare
  `[Pasal 26 ayat 3]` (a full sentence in the default). A hypothesis, not a finding: on the 40
  the answers that weren't full went the other way (3 to 0). A later wording shouldn't end on
  "alone".
- **One sentence moved many unrelated answers,** so 2 against 0 on 8 questions can't be
  credited to what the sentence says: there was no control sentence of similar length.
  Counted after the run: it changed 37 of 70 answers on the 60 (33 of the 55 guard
  questions) and 18 of 50 on the 40 (15 of 37). At temperature 0 the default reproduced S24d
  exactly on the 60 (below); on the 40 there was no earlier run of this setup to check
  against. The guard's changes are of that kind: gained ho-en-11 (a refusal with the gold
  clause shown, now answered) and ho-id-12 (`[Batasan 62 ayat 1]` now `[Pasal 62 ayat 1]` in a
  sentence); lost en-11 (another clause cited), ho-id-15 (now says the substitute penalty is
  prison, citing Pasal 71 ayat (4), where the default said a freeze of the corporation's
  business, from Pasal 72 ayat (1)) and id-22 (the same text plus a sentence, with no brackets
  at all). Also counted after the run and not tested: citation precision fell in both sets
  (table), and full answers were 48 and 48 on the 60, 29 and 33 on the 40. The guard could
  only have seen a large loss.
- **With S24i's and S24j's readings on**, the default already has 7 of the 8 right, so at
  most 1 could be gained: it is 1 against 1 (gains ho-id-19, loses en-02, whose new
  `[Pasal 19 ayat 1]` is invalid), and the same 2 against 3 on the 92.

**The re-run default reproduced S24d's** on all 70 questions: the same contexts and the same
answers, 44 of 60 valid gold citations. On the 40, this setup (no reranker) also got 29 of 40,
as the pick with the reranker did in S24f.

**How it ran** (excerpts of the local logs in
[`run-log.txt`](docs/results/pasal-1-prompt/run-log.txt); the logs themselves aren't
published). The first attempt was stopped by the memory watchdog at 39.9 GB committed,
during the first run, and its replies were thrown away (the registered rule). Ollama 0.40.18
now loads models without memory-mapping on Windows, so each loaded model's weights count
against the commit limit, and the server had kept the generator loaded while the judge
loaded. The second attempt ran with `OLLAMA_MAX_LOADED_MODELS=1` on the private server, so
the generator is unloaded before the judge loads. That changes when a model loads, not what
it replies: the re-run default matched S24d's 70 of 70. It ran all four runs without a stop,
at a peak of 18.3 GB RAM and 38.6 GB committed (sampled every 10 s).

**Against the expectation written before the run:** no detectable difference, as expected,
with 2 gains and no losses on the 8, inside the expected 1 to 3. But the expected fixes,
en-02 and ho-en-18, are exactly the two that didn't happen.

Re-run it with `OLLAMA_HOST=http://127.0.0.1:11435 OLLAMA_URL=http://127.0.0.1:11435
OUT=docs/results/pasal-1-prompt/golden CACHE=data/cache/s24k bash scripts/variants.sh default
cite-pasal-1`, then the same with `OUT=docs/results/pasal-1-prompt/heldout
GOLDEN=data/golden/heldout.yaml` (a server started as above, with
`OLLAMA_MAX_LOADED_MODELS=1`), then `uv run python scripts/pasal_1_prompt_table.py`.

## A prompt that calibrates refusal, against a control sentence, measured

Two findings above point at the refusal line rather than at wording. The default refuses some
questions whose gold clause is in its context, and the prompts that asked for fuller answers
turned some correct refusals into answers the cited clause doesn't support. An opt-in flag,
`pdp-rag generate --calibrate-refusal`, adds one sentence before the refusal line: "Use the
refusal line below only when no excerpt in <context> addresses the question; when one does,
answer from the excerpts that do and cite them." The Indonesian version says the same; it is
Claude's wording, not checked by a native speaker. S24k showed that one added sentence moves
many unrelated answers, so this test has a third arm: `--control-sentence`, a placebo of the
same length (26 words in each language) in the same place, which says only how the excerpts
are laid out: "The excerpts in <context> are listed in the order in which the search returned
them, and they are separated from one another by single blank lines."

**The rule, pushed before any model ran**
([`docs/prereg-s24l-refusal-prompt.md`](docs/prereg-s24l-refusal-prompt.md), commit
`602c70e`, its CI run created 17:34:31Z; the first model load was at 00:38:07 by the PC's
clock, which ran 85 s behind api.github.com's that night, so about 17:39:32Z):

- **The setup** is the project's default retrieval (clause chunks, dense, no reranker, k = 5),
  on the 60 and on the 40 held-out questions, each with the same 10 unanswerable questions:
  default, calibrate and control in each set, on the private Ollama server with its prompt
  cache off. Retrieval doesn't depend on the prompt, so every arm saw the same contexts.
- **The primary measure** is refusal on the 87 answerable questions whose gold clause was in
  the context (52 of the 60, 35 of the 40), calibrate against control, by the exact McNemar
  test, both sets pooled.
- **The guards**: valid gold citation on all 100 answerable questions (calibrate against
  control, same test); a count on the 13 answerable questions without their gold clause
  (calibrate may answer at most 2 more of them than the control); and, in each set, 9 of 10
  unanswerable questions refused and faithfulness of at least 4.5.
- **Known before the run:** the last default run of this setup (S24k) refused 6 of the 87,
  so a pass needed about 6 against 0; it was unlikely. The code's default doesn't change in
  this session whatever the verdict.

From [`docs/results/refusal-prompt/`](docs/results/refusal-prompt/)
([`summary.json`](docs/results/refusal-prompt/summary.json)). The last four columns were
reported but not part of the rule:

| Set | Run | Refused, gold clause shown | Refused, gold clause not shown | Valid gold citation | Unanswerable refused¹ | Faithfulness² | Helpfulness | Citation precision | Full answers | Answers changed from default |
|---|---|---|---|---|---|---|---|---|---|---|
| The 60 | default | 2 of 52 (en-18, en-22) | 4 of 8 | 44 of 60 | 10/10 | 4.74 | 4.19 | 0.862 | 48 | – |
| The 60 | `--calibrate-refusal` | 1 (en-22) | 2 | 48 of 60 | 10/10 | 4.77 | 4.12 | 0.851 | 52 | 33 of 70 |
| The 60 | `--control-sentence` | 1 (en-22) | 4 | 45 of 60 | 10/10 | 4.82 | 3.96 | 0.898 | 50 | 30 of 70 |
| The 40 | default | 4 of 35 (ho-en-11, ho-en-13, ho-id-16, ho-id-18) | 4 of 5 | 29 of 40 | 10/10 | 4.84 | 4.16 | 0.983 | 29 | – |
| The 40 | `--calibrate-refusal` | 2 (ho-id-16, ho-id-18) | 4 | 30 of 40 | 10/10 | 4.88 | 4.15 | 0.924 | 32 | 25 of 50 |
| The 40 | `--control-sentence` | 2 (ho-id-16, ho-id-18) | 4 | 30 of 40 | 10/10 | 4.94 | 4.38 | 0.924 | 32 | 18 of 50 |

¹ The same 10 questions with the same prompts in both sets, so the 40's runs took the 60's
replies from the reply cache: one observation per arm, shown twice. ² The judge's mean over
the answers that weren't refusals. The judge sees each arm's own system prompt, so the
calibrate arm was graded against an instruction the others didn't have.

**The registered verdict is "no detectable difference".** On the 87 questions the two
sentences refused exactly the same 3 (en-22, ho-id-16, ho-id-18): no discordant pair,
p = 1.0. Valid gold citation was 78 against 75 (5 against 2, p = 0.45), the calibrate arm
answered 2 more of the 13 questions without their gold clause (under the limit of 3), and
no floor was missed. The flag stays opt-in and is not recommended.

What it shows, read with the answers:

- **Both sentences stopped refusing the same 3, and only one of those is a real fix.**
  Against the default (6 refused), each sentence answered en-18, ho-en-11 and ho-en-13
  (3 against 0 for each, p = 0.25, reported, not tested). en-18's default was a full answer
  with the refusal line tacked on (counted as a refusal), which both arms dropped; ho-en-13
  became the bare citation `[Pasal 56 ayat 2]` in both arms, the wrong article (the gold,
  Pasal 60, was shown); only ho-en-11 became a right answer, identical in both arms. So the
  calibrating sentence did no more here than a neutral sentence about the layout. Without
  the control arm, 6 down to 3 would have read as the calibration working.
- **Its only refusal difference from the control was to answer 2 questions it should have
  refused, both wrongly.** en-09 asks whether a business can rely on its legitimate
  interests; the gold, Pasal 20 ayat (2), wasn't shown. The answer says it can't without
  explicit consent, citing Pasal 23 (a contract clause without consent is void). id-03 asks
  whether keeping friends' numbers for personal use is covered; the gold, Pasal 2 ayat (2)
  (the law doesn't apply to personal or household processing), wasn't shown. The answer is
  `[Terikat] [Pasal 2 ayat 1]`, "bound", the opposite. The judge gave them faithfulness 4 and
  4. id-03 even counts as a valid gold citation, because the check matches the gold article,
  Pasal 2. These are the same failure as `--sentences` and `--cited-sentences`.
- **Guard 3 passed only because of how it counts refusals.** A third question without its
  gold clause, id-27 (who forms the supervisory authority, and to whom it reports), went from
  the bare refusal line to a sentence restating Pasal 60 huruf b (shown, but not cited) about
  the institution's powers, followed by "Tidak ditemukan dalam UU PDP" for what was asked: a
  fair partial answer. The registered measure counts any reply containing the refusal line as
  a refusal, so it stays one. Counting only whole-reply refusals (checked after the run, not
  registered), the calibrate arm answers 8 of the 13 against the control's 5, which would
  have met the limit of 3 and given "answers without the gold clause", though on this reply
  without a wrong statement. Either way the flag is not recommended.
- **The citation guard's 5 against 2 is 3 citation forms and 2 broken answers.** The forms:
  en-02 (`[Pasal 1 nomor 7]`, which the check reads as Pasal 1, against the control's
  `[Pasal 1 ayat 7]`), en-03 (`[Pasal 19]` against the control's `[Pasal 19 ayat 1]`, a
  clause that doesn't exist) and id-24 (the control's answer has no bracketed citation). The
  broken ones: id-03 above, and ho-id-19, where both arms switch into Chinese mid-answer (as
  the default does); the calibrate arm's answer cites `[Pasal 1 nomor 8]` before switching,
  the definition of a corporation, not of a public body (nomor 9), and the check counts it as
  Pasal 1 (the Chinese part then quotes the right definition and reaches the right
  conclusion). The control's two are id-25 (the calibrate arm cites Pasal 56 ayat (2), not the
  gold Pasal 55 ayat (2)) and ho-id-12 (`[Pasal 62 ayat 1]` against the calibrate arm's
  `[Batasan 62 ayat 1]`).
- **Either sentence moves many answers:** 33 and 30 of 70 on the 60, 25 and 18 of 50 on the
  40, against S24k's one sentence at 37 and 18; the two sentences' answers differ from each
  other on 36 of 70 and 20 of 50. On outcomes, the neutral sentence alone moved 3 refusals
  (3 against 0) and 6 valid gold citations (4 against 2) against the default. A few gains or
  losses from a one-sentence change on 100 questions are within that.
- **Of the 3 refusals left, two are defensible.** "Gold clause shown" means any gold clause.
  en-22's gold is Pasal 50 ayat (1) and Pasal 46 ayat (1), and only Pasal 46 (the duty to
  notify) was shown, not the exception in Pasal 50 the question asks about; ho-id-18 was
  shown Pasal 17 ayat (1), not the law-enforcement exception in ayat (2). Refusing those is
  arguably right. ho-id-16 had its whole gold, Pasal 75, in the context: a real false
  refusal, in every arm. All three are type "negative" in the gold set (en-22 and ho-id-18 ask about an
  exception, ho-id-16 whether the old rules lapse).

What it doesn't show: it is one wording, one placebo, one model and one retrieval setup. The
primary's 87 questions include questions with two gold clauses where only the one that
doesn't answer was shown (en-22, ho-id-18), a weakness of the registered measure. The 10
unanswerable questions are off-topic, so they can't show whether a prompt makes the model
answer in-topic questions the law doesn't cover; the 13 answerable questions without their
gold clause are the nearest check, and that is where the calibrating sentence went wrong.
A guard for a later test should count wrong or unsupported answers, not answers.

**The re-run default reproduced S24k's** on all 120 prompts (70 on the 60, 50 on the 40): the
same contexts and the same answers, 44 of 60 and 29 of 40 valid gold citations.

**How it ran** (excerpts of the local logs in
[`run-log.txt`](docs/results/refusal-prompt/run-log.txt)). All six runs' answers came first,
then the 14B judge alone graded all six from the cached answers, each judge load waiting
until the PC's committed memory was at or under 28.0 GB (it waited 2 minutes, at 29.9 GB, for
the first). The report's `generation_run` ids are that second pass, whose answers all came
from the cache. There was no stop: peaks of 21.0 GB RAM in use and 38.4 GB committed (sampled
every 10 s). Each pass was one `pdp-rag generate` per run, in the order above, with
`--model ollama:qwen2.5:7b-8k --num-ctx 8192 --cache data/cache/s24l` plus the arm's flag (and
`--golden data/golden/heldout.yaml` for the 40), both models unloaded first: in the first pass
with `--judge mock:none` (which exits with an error for the missing grades, by design; those
reports were thrown away), in the second with `--judge ollama:qwen2.5:14b-8k --out
docs/results/refusal-prompt/<set>/<arm>.json`. The server log shows 6 loads of the 7B in the
first pass and 6 of the 14B, none of the 7B, in the second.

**Against the expectation written before the run:** the calibrate arm did answer 3 of the 6
false refusals and turn 2 refusals without the gold clause into answers, as expected, but
the control sentence was expected to move 0 to 2 and answered the same 3. The expected
verdict was right for the wrong reason: no difference because the placebo did as well.

Re-run it with `OLLAMA_HOST=http://127.0.0.1:11435 OLLAMA_URL=http://127.0.0.1:11435
OUT=docs/results/refusal-prompt/golden CACHE=data/cache/s24l bash scripts/variants.sh default
calibrate-refusal control-sentence`, then the same with
`OUT=docs/results/refusal-prompt/heldout GOLDEN=data/golden/heldout.yaml` (a server started
as for S24k, with `OLLAMA_MAX_LOADED_MODELS=1`), then
`uv run python scripts/refusal_prompt_table.py`. That runs the answers and the judge per run
rather than in two passes; at temperature 0 it should give the same replies (the default
reproduced S24k's, which ran that way).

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
[`src/pdp_rag_eval/support.py`](src/pdp_rag_eval/support.py), run by
[`scripts/citation_support.py`](scripts/citation_support.py). It reads saved answers only; no
answer was generated.

**The rule, pushed before any model ran**
([`docs/prereg-s24o-citation-support.md`](docs/prereg-s24o-citation-support.md), commit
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

From [`docs/results/citation-support/`](docs/results/citation-support/)
([`summary.json`](docs/results/citation-support/summary.json); every verdict, reason and raw
reply in [`answers.json`](docs/results/citation-support/answers.json)):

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
[`run-log.txt`](docs/results/citation-support/run-log.txt)). One attempt, final: started
00:27:10Z, finished 00:30:59Z (3 min 49 s for 252 requests), on a private Ollama server
(port 11435, `LLAMA_ARG_CACHE_RAM=0`, `OLLAMA_MAX_LOADED_MODELS=1`; its log says "prompt
cache is disabled") with one model load, the judge's, and nothing else loaded; the main
server on 11434 had no model loaded either (its `/api/ps` was empty before the run). The
script's memory gate (at most 28.0 GB committed) passed; it doesn't record its reading, and
the watchdog's last logged peak before it was 24.39 GB. Committed memory peaked at 34.9 of 40.1 GB with the judge loaded; RAM in use stayed under 22.3 GB.
The commit watchdog the registration names logged only those peaks, and the server log has
no restart, so the line written before `answers.json` was opened is `watchdog: none`
([`attempts.txt`](docs/results/citation-support/attempts.txt)). Departures from the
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
([`docs/prereg-s24p-new-answers.md`](docs/prereg-s24p-new-answers.md), part 1 in `40e26d9`,
its CI run created 2026-12-16 19:05:23Z; part 2, with the counts and the prompt hash, in
`981fbf2`, 19:12:02Z, before any judge request: `run` refuses unless HEAD is on
`origin/main`, and its start line names `981fbf2`):

- **The answers:** three generators this repository had never used for answers, llama3.1:8b,
  gemma3:12b and sailor2:8b (built on Qwen2.5, the judge's family), each answering all 110
  questions (the 60, the 40 and the 10 unanswerable) with the default prompt at temperature
  0, on the contexts the default setup (clause chunks, dense, no reranker) had retrieved and
  recorded for S22 and S24l ([`scripts/new_answers.py`](scripts/new_answers.py) rebuilds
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

From [`docs/results/citation-support-s24p/`](docs/results/citation-support-s24p/)
([`summary.json`](docs/results/citation-support-s24p/summary.json); every verdict, reason
and raw reply in [`answers.json`](docs/results/citation-support-s24p/answers.json); the
answers in [`new-answers/`](docs/results/new-answers/)):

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
[`run-log.txt`](docs/results/citation-support-s24p/run-log.txt)). Generation 02:04 to 02:08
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
([`docs/prereg-s24q-gemma-judge.md`](docs/prereg-s24q-gemma-judge.md), `87792b2`, its CI run
created 2026-12-16 19:54:40Z; the code in `f8daff9` and `f10c987`, after one fresh review):

- **Not blind.** The answers, qwen2.5:14b-8k's verdicts and the post hoc reading were public
  and read; only gemma3:12b's verdicts were unseen. The judge was chosen *because* S24p
  failed, so the registration said a pass would call for a test on answers neither judge had
  seen, not count as a replication.
- **What changed with the judge:** its digest (`b92b2185…`, registered from the model store
  and matched by the server), a 4,096-token context bound (gemma3:12b's default on this PC; the
  server's log showed `n_ctx = 4096`), and a 20 GB memory gate. A separate script,
  [`scripts/citation_support_s24q.py`](scripts/citation_support_s24q.py), adds the study to
  `citation_support.py` without editing it, so S24p's `summary` still rebuilds byte for byte.
- **Verdict:** S24p's: "fit as a screen" at 17 or more of 23 caught and at most 17 of 178
  flagged; "misses" at 10 or fewer caught; otherwise "partial".
- **Secondary:** the same rule without the answers gemma3:12b wrote (13 and 100), because a
  judge may treat its own text differently; and a paired table against S24p's judge.
- **Expected beforehand:** 15 to 20 caught, 10 to 25 flagged; "fit" the likeliest verdict
  (40%), "misses" the least (5%).

From [`docs/results/citation-support-s24q/`](docs/results/citation-support-s24q/)
([`summary.json`](docs/results/citation-support-s24q/summary.json); every verdict, reason and
raw reply in [`answers.json`](docs/results/citation-support-s24q/answers.json)):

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
[`run-log.txt`](docs/results/citation-support-s24q/run-log.txt)). 02:58:47 to 03:03:33 local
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

**The revised question** ([`src/pdp_rag_eval/support_s24r.py`](src/pdp_rag_eval/support_s24r.py);
`support.py` is not edited): a citation is right only if the excerpt (1) is about what the
question asks and (2) says what the answer says where it cites it, checked in that order; the
judge names the point the question asks about and the point the excerpt is about, and is told
what counts as a different point (another right or duty, another party, another step of the
same process, a duty where a sanction is asked about, a general rule where a special case is).
Everything else is S24o's check: the same inputs, verdicts, flag and parser.

**How it was developed, on answers already read (in sample).** Three versions were run on
S24p's 312 answers with the same judge, every verdict kept in
[`docs/results/citation-support-s24r-dev/`](docs/results/citation-support-s24r-dev/); the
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
([`docs/prereg-s24r-revised-question.md`](docs/prereg-s24r-revised-question.md), part 1 in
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

From [`docs/results/citation-support-s24r/`](docs/results/citation-support-s24r/) and
[`citation-support-s24r-original/`](docs/results/citation-support-s24r-original/)
(`summary.json` and every verdict, reason and raw reply in `answers.json`; the answers in
[`new-answers-s24r/`](docs/results/new-answers-s24r/)):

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
[`run-log.txt`](docs/results/citation-support-s24r/run-log.txt)). 2026-12-17, on a private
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

**What the judge is shown** ([`src/pdp_rag_eval/support_s24s.py`](src/pdp_rag_eval/support_s24s.py);
`support.py` is not edited): for each cited clause, besides S24o's four parts, the text of
every other clause the same answer cites (`<other_cited>`) and of the clauses the cited
clause refers to with "sebagaimana dimaksud dalam|pada …" (`<referenced>`; one level, ranges
skipped, nothing shown twice), each block only when it has something in it. The system prompt
is S24o's plus one sentence, the two new tags in its list of tags, and one rule saying what the blocks are for ("use them only to see
which part of the answer each excerpt is cited for … neither makes this excerpt support what it
doesn't say itself"); the verdict definitions and the closing request are S24o's, unchanged.

**Developed on answers already read (in sample).** One version, run on S24p's and S24r's
answers with the same judge (every verdict in
[`docs/results/citation-support-s24s-dev/`](docs/results/citation-support-s24s-dev/)), frozen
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
([`docs/prereg-s24s-what-the-judge-is-shown.md`](docs/prereg-s24s-what-the-judge-is-shown.md),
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

From [`docs/results/citation-support-s24s/`](docs/results/citation-support-s24s/) and
[`citation-support-s24s-original/`](docs/results/citation-support-s24s-original/)
(`summary.json` and every verdict, reason and raw reply in `answers.json`; the answers in
[`new-answers-s24s/`](docs/results/new-answers-s24s/)):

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
[`run-log.txt`](docs/results/citation-support-s24s/run-log.txt)). 2026-12-17, on a private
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

## The text, and the six corrections

The official copy (JDIH BPK, `peraturan.bpk.go.id`) is a scanned PDF whose text layer is
OCR full of errors ("pernmsesan", "pedanjian", "Pasa722"). Indonesian Wikisource has a
proofread transcription of the same scan, so `pdp-rag fetch` takes the text from there
(revision 102352) and rebuilds the legal numbering from the page's lists: on Wikisource
the "(2)" of an ayat and the "a." of a point live in HTML list counters, not in the text.

A cross-check of every article against the official scan's OCR, counting clauses and
points, found where the transcription differs from the law. (A seventh suspect, Pasal 1
point 9 split over two lines, turned out to be this project's converter keeping a newline
inside one list item; the converter was fixed instead.) The fixes are data, in
[`src/pdp_rag_eval/corrections.json`](src/pdp_rag_eval/corrections.json), each with its
evidence; each must match exactly once, or loading fails.

| Pasal | The transcription | The official text |
|---|---|---|
| 4 ayat (3) | points a-e, "kewarganegaraan" missing | a-f, c is "kewarganegaraan" (checked on the scan's image: the OCR had dropped the word too) |
| 20 ayat (2) | points c and d merged, so d-f read as c-e | a-f |
| 10 ayat (1) | "mengajukan pengambilan keberatan atas tindakan keputusan" | "mengajukan keberatan atas tindakan pengambilan keputusan" |
| 16 ayat (1) | "penyebarluasan, pengungkapan" | "penyebarluasan, atau pengungkapan" |
| 21 ayat (1) | point f without "; dan" | "...; dan" |
| 33 | "kesehatan, fisik" | "kesehatan fisik" |

The two structural ones would have made an answer cite the wrong point: Wikisource's
"Pasal 20 ayat (2) huruf d" is the law's huruf e. Two more possible slips (Pasal 16 ayat
(2) huruf a, Pasal 21 ayat (1) huruf e) could not be read in the OCR and are left as they
are. Statutes are not copyrighted in Indonesia (UU No. 28 Tahun 2014, Pasal 42), so the
text is in the repository: [`data/uu-27-2022.txt`](data/uu-27-2022.txt).

That file is Wikisource's text as it is; the corrections are applied when it is loaded, and
have been since the first commit, so every number in this README (and the gate's
recording) is on the corrected law. Read on its own, the file still shows Pasal 20 ayat (2)
c and d on one line, which a review on 2026-12-12 took for an open defect. A scan of the
whole law for a point run into another (text after a semicolon beyond a closing "dan" or
"atau", or a point's marker inside a line) finds that one place in the transcription and
none after the corrections; a test keeps it that way. The official scan (page 11) has c
and d as two points. A second test checks that every clause's point letters run a, b, c…
and its numbered points 1, 2, 3… (again under each letter) with no gap; the loader already
requires Pasal 1 to 76 and each article's ayat (1) to (n) in order. It finds no gap, in the
transcription or after the corrections: the two missing points (Pasal 4 and 20) left the
letters after them shifted up, not skipped, so this check would not have found them.

What the Pasal 20 correction does to retrieval, measured by re-running the matrix without
it (`uv run python scripts/without_correction.py 20`,
[`docs/results/without-p20.json`](docs/results/without-p20.json)): on clauses, nothing in
five cells, and in hybrid+rerank one question at hit@5 (id-25, a Pasal 55 question:
Pasal 20 ayat (2) is in neither run's top 5, but its changed text and word counts shifted
the edge of the 20 candidates the reranker reorders); the two Pasal 20 questions (id-16,
en-09) don't move in any clause cell. On word windows, the one word the correction adds
("d.") shifts every later window by one word. The dense, reranked and hybrid cells' hit@k
counts move by 1 to 4 of 60 (up to 4 more hits without the correction, up to 2 fewer;
fixed-256/hybrid hit@5: 50 with it, 54 without), and up to 9 questions change in one cell.
en-09, a Pasal 20 question, is among them: in 6 window cells it hits at some k without the
correction and misses with it; the windows hold the same words apart from that "d.", so
this is where their boundaries fall, not a cost of the correction.
So a difference of a few questions between window cells can come from where the windows
happen to fall. (With the corrections, a re-run on 2026-12-13
reproduced [`docs/results/matrix-s22.json`](docs/results/matrix-s22.json) exactly: all 18
cells, every question's top 5.)

## How it works

```mermaid
flowchart LR
    W[Wikisource<br/>proofread HTML] -->|fetch: numbering<br/>rebuilt from lists| T[data/uu-27-2022.txt]
    C[corrections.json] --> P
    T --> P[law.parse<br/>76 Pasal, 156 ayat]
    P --> S[structural<br/>one chunk per ayat]
    P --> F[fixed-256 / fixed-512<br/>word windows]
    S & F --> E[bge-m3 via Ollama<br/>1,024-d, cached]
    E --> V[(Postgres + pgvector<br/>HNSW, cosine)]
    Q[question, ID or EN] --> E2[bge-m3] --> V --> H[top-k chunks<br/>with citations]
    H --> G[generator via llm-evalkit<br/>answer + Pasal labels]
    G --> J[llm-evalkit judge<br/>+ language check]
    G --> K[citation checks<br/>exist, retrieved, gold]
    V -.->|optional| RR[bge-reranker-v2-m3<br/>reorders the top 20] -.-> H
    A[FastAPI /ask] --> E2
    K --> A
    A --> TR[(traces table)]
    U[Streamlit page] --> A
    R[(gate/: recorded<br/>vectors and replies)] -->|replayed in CI| GT[pdp-rag gate]
```

- **Structural chunks** are one clause each, with a first line naming it and its chapter
  ("UU PDP Pasal 20 ayat (2) (BAB VI Kewajiban Pengendali ...)"), so whatever is retrieved
  is one citable unit. An article without numbered clauses is one chunk.
- **Fixed windows** cut the same text every 256 or 512 words, overlapping by 32, blind to
  the structure: the baseline the matrix compares against. A window records every
  article it touches, so it can still be scored against gold articles.
- **Embeddings** are bge-m3 (multilingual, so an English question can find Indonesian
  text) through Ollama's `/api/embed`, cached on disk by model and text.
- **pgvector** holds every strategy in one table; re-ingesting a strategy replaces its rows
  in one transaction.

## Quickstart

The first block builds the index and asks it two questions; the second measures everything.
[Use it](#use-it) is the short way to the API and the page. Needs
[uv](https://docs.astral.sh/uv/), Docker and [Ollama](https://ollama.com) with `ollama pull bge-m3`.

```bash
git clone https://github.com/Julminus/pdp-rag-eval
cd pdp-rag-eval
uv sync
docker compose up -d --wait postgres      # Postgres 17 + pgvector on 127.0.0.1:5434
uv run pdp-rag ingest                     # the three chunkings, embedded and indexed
uv run pdp-rag search "Berapa denda maksimal untuk mengumpulkan data pribadi secara melawan hukum?"
uv run pdp-rag search "Can I ask a company to delete my data?" --strategy fixed-512
```

```bash
uv run pdp-rag evaluate                   # retrieval over the golden set
uv run pdp-rag generate                   # answers + judge (ollama pull qwen2.5:7b, then ollama pull qwen2.5:14b)
uv sync --extra rerank --extra ui        # torch + bge-reranker-v2-m3, for --rerank (uv sync keeps only the extras named)
uv run pdp-rag evaluate --rerank BAAI/bge-reranker-v2-m3   # the retrieval matrix
bash scripts/generation_matrix.sh         # answers for every cell (first, for 7b and 14b: ollama create qwen2.5:7b-8k -f ollama/qwen2.5-7b-8k.Modelfile)
```

`make test` runs the tests with a fake embedder (no Ollama needed; CI does the same) on the
compose Postgres (`make db`); without it the database tests skip and the run fails its 90%
coverage floor, while `uv run pytest` runs the rest without the floor. `make test-ollama`
runs the three that call bge-m3. `pdp-rag fetch` re-downloads the text from Wikisource;
the corrections then tell you if the transcription changed under them.

## Design decisions and trade-offs

- **Wikisource, not the official PDF.** Retrieval over OCR errors would be measuring the
  OCR. The cost is trusting volunteers' transcription, which is why every article was
  cross-checked against the official scan, and why the corrections fail loudly if the
  page changes.
- **Corrections as data, not edits.** The committed text is exactly what Wikisource
  serves; the fixes sit in their own file with the reason for each. Re-fetching can't
  silently undo them, and anyone can audit them.
- **One clause per chunk.** A clause is the unit a lawyer cites, and the answers cite it.
  Clauses are short (median 22 words), so a question can match a clause that only makes
  sense with its article; the matrix measured the alternative, and 256- and 512-word
  windows retrieved about as well but answered worse.
- **A reranker as an optional extra.** It needs torch and a GPU for 60 ms a question, and on
  this set it doesn't significantly improve clause/dense's answers (45 against 44 of 60,
  p = 1.0), so the project runs without it, a stated departure from the rule's pick (see the
  matrix); `uv sync --extra rerank` adds it.
- **pgvector, not a separate vector database.** 191 vectors fit anywhere; Postgres keeps the
  chunks, their metadata, the vectors and the API's traces in one place.
- **Sizes in words.** bge-m3 splits Indonesian words into more than one token each, so a
  512-word window is several hundred tokens more than 512, still well inside its 8,192.

## Limits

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
- **A small, machine-written golden set.** 60 questions, written by a Claude subagent and
  corrected by two more; no lawyer or native speaker has read them. With 60 questions, a
  difference of a few is noise (the matrix section shows the paired tests). The 10
  unanswerable questions are all off-topic.
- **One small local generator and judge.** qwen2.5:7b answers and qwen2.5:14b grades, both
  through Ollama on one GPU (S24p's answers also came from llama3.1:8b, gemma3:12b and
  sailor2:8b, S24r's from llama3.2:3b, qwen2.5:3b and gemma3:4b, and S24s's from mistral:7b,
  aya-expanse:8b, granite3.3:8b and phi4-mini:3.8b, for the citation check only, and S24q's judge was gemma3:12b). The judge flagged only 2 of the 4 invalid citations and scores
  refusals erratically, which is why the citation checks are code.
- **Only the body of the law.** The elucidation (Penjelasan) is not in the index yet.
- **The law as enacted in 2022, not as it stands now** (checked 2026-12-21 by Claude, not a
  lawyer; [sources, quotes and affected questions](docs/law-status.md)). Two passages of the
  text the assistant answers from are superseded:
  - **When a data protection officer is required, Pasal 53 ayat (1).** On 2025-07-30 the
    Constitutional Court (Putusan MK No. 151/PUU-XXII/2024) declared the word "dan" (and) at
    the end of letter b to have no binding force "sepanjang tidak dimaknai 'dan/atau'" (own
    translation: as long as it is not read as "and/or"). The corpus still says "dan", which can
    be read as needing all three conditions; now meeting any one is enough. This touches id-24.
  - **The maximum criminal fines, Pasal 67 and 68.** Since 2026-01-02, UU No. 1 Tahun 2026 sets
    them at "kategori IV" (Pasal 67) and "kategori V" (Pasal 68) of the new Criminal Code,
    Rp200 million and Rp500 million for a person. The corpus still says Rp4 to 6 billion. The
    prison terms are unchanged. This touches id-29, and ho-en-14 and ho-id-20 of the held-out
    40.

  An answer that repeats the old wording is right about this corpus and wrong about today's
  law; the scores here measure only the first. The clauses the golden set points to are still
  the right ones. The new Criminal Code also has general rules that bear on the law's criminal
  articles without changing their text, such as administrative sanctions first
  ([section 3](docs/law-status.md#3-criminal-code-rules-that-bear-on-the-criminal-articles-since-2026-01-02)).
  The implementing regulation (PP No. 33 Tahun 2026, reported to take effect on
  2027-01-16) is not in the corpus either.
- **Bilingual questions, monolingual text.** There is no official English text; English
  questions are answered from the Indonesian articles.
- **A local service.** `/traces` holds every question asked and has no authentication;
  the API and page are meant for 127.0.0.1, not the internet.

## How this was built

[Claude Code](https://claude.com/claude-code), Anthropic's coding agent running Claude Opus,
wrote this repository from a written plan (not in the repository), in one run started by
hand on the night of 2026-12-09 and finished early the next morning, at the repository owner's
request: six sessions, one after another. After each, two fresh Claude reviewers read the
work (the second only the fixes); their findings, and what changed because of them, are in
the commit messages. Every commit carries a `Co-Authored-By: Claude Opus 5.5` trailer and
was made under the owner's git identity.

**What Claude wrote:** the code, the tests, this README (the failure analysis included,
read against the law's text) and the 10 unanswerable questions. The cross-check of the
transcription was done by a Claude subagent reading the OCR against the transcription; the
one correction that adds a word (Pasal 4) was then checked by eye on the scanned page.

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

**What still needs a person:** a native speaker's and a lawyer's read of the corrections
and of the golden questions, which a Claude subagent wrote (each gold clause and quote is
checked against the law by code, and two more subagents read all 60 and added gold
articles to four questions; whether each gold is the *right* answer is a legal reading no person has
checked).

## What's next

1. The failures above: unanswerable questions *inside* the law's topic, written and
   reviewed by a person before looking at answers. The other two parts are
   [measured](#two-fixes-for-the-wrong-point-citations-measured): the compare prompt didn't
   help. Neighbour context answered 49 of 60 against 44, but
   [on 40 new questions](#both-on-40-new-questions-measured), with the reranker on, it was 30 against 29 (3 against
   2, p = 1.0), so it is not worth its extra 120 words a question (unanswerable questions
   included) and is dropped.
2. Two prompts asked for full sentences. The first, `--sentences`, was
   [tested on its own](#a-prompt-that-asks-for-full-sentences-measured). It passed its
   pre-registered rule (full answers 48 to 56, p = 0.008; two of the gains were correct
   refusals turned into wrong answers), but it dropped bracketed citations (valid gold
   citation 44 to 39, not significant). The second, `--cited-sentences`, asks to keep the
   brackets. [On 40 new questions](#both-on-40-new-questions-measured) it mostly kept them,
   but it made no detectable difference (full answers 36 against 32, 4 against 0,
   p = 0.125), and two of its four gains were again lost refusals. What these questions point
   to instead is refusal itself. The default refused 5 of 40 with the gold clause in its
   context. Without the gold clause, `--cited-sentences` turned 2 of the default's 3 correct
   refusals into answers citing a clause that doesn't support them (id-03's is also wrong;
   id-11's conclusion is right), as `--sentences` did with 2 on the 60. So the next test is of
   refusal, not wording. Pasal 1 cited by its definition number (`[Pasal 10]` for
   definition 10) is now [read as Pasal 1](#pasal-1-cited-by-its-definition-number-read-as-pasal-1)
   by an opt-in check: 11 of the 1,760 saved answers, all 11 gains, none lost. The commoner
   `[Pasal 1 ayat N]` is [read as Pasal 1 too](#pasal-1-cited-with-its-definition-number-as-a-clause-read-as-pasal-1)
   by a second opt-in check: 34 answers, all gains, none lost, though 5 of them cite the
   wrong definition number (the gold is the whole article). A prompt that asks for
   `[Pasal 1]` on a definition was then [tested on the 60 and the 40](#a-prompt-that-asks-for-pasal-1-on-a-definition-measured):
   no detectable difference (2 against 0 on the 8 definition questions, p = 0.5; 2 against 3
   elsewhere), and it didn't fix the two answers it was written for (en-02 kept
   `[Pasal 1 ayat 7]`, ho-en-18 moved to `[Pasal 10]`; en-01's answer became the bare
   `[Pasal 1]`). That wording is not recommended. The opt-in readings already count most of
   these answers, so another wording, which would need a control sentence of similar
   length, is not a priority. The refusal test then
   [ran, with that control](#a-prompt-that-calibrates-refusal-against-a-control-sentence-measured):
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
   [ran as registered](#a-check-of-what-an-answer-says-measured) on 2026-12-16: a judge
   reads each cited clause's text from the law and says whether it supports what the answer
   says where it cites it. Its verdict is "fit as a screen", on the threshold: it caught 11
   of the 15 known wrong-point citations (at least 11 needed) and flagged 15 of the 172
   answers the code checks call fully correct (limit 10%); by Claude's post hoc, non-blind
   reading, 10 of those 15 have real errors. Its rule recommended it as an opt-in screen that
   sends flagged answers to a person, not as a score; it isn't wired into the pipeline. It
   was then [tested on 312 answers nobody had read](#the-same-check-on-answers-nobody-had-read-measured)
   (S24p: three other generators, a catch set made by code from the gold annotations) and
   **did not replicate**: it caught 14 of 23 answers citing no gold article (17 needed), though
   it flagged only 12 of 178 fully correct answers. By Claude's post hoc, non-blind reading
   every one of the 23 cites a clause for the wrong point (one borderline), and 6 of the 9 misses restate a clause for a question it isn't about,
   so the next step was how the judge checks, not the catch set: for example, showing it the clauses a
   cited clause refers to, or asking first which question the clause answers, each tested
   on answers nobody has read, which item 1's in-topic unanswerable questions would still
   provide (both have since been tried: S24s and S24r, below). Until one passes, the check is not
   recommended as a screen. Changing the judge to gemma3:12b
   [didn't help](#the-same-check-with-another-judge-measured) (S24q, pre-registered, the
   answers already read): it caught 6 of the 23 ("misses"), none that qwen2.5:14b-8k had
   missed, and flagged 2 of 178; by Claude's post hoc, non-blind reading it passes clauses
   that say the right thing about the wrong question. As registered, the next suspect was the
   check itself (what the judge is shown and the question it is asked) rather than which
   model judges, though one other judge on 23 answers can't rule that out. A
   [revised question](#a-revised-question-for-the-check-tested-on-fresh-answers) (S24r: is
   the clause about what the question asks, then does it support the statement), developed on
   S24p's answers and tested, pre-registered, on 297 fresh ones, caught 17 of 22 but flagged
   13 of 113 fully correct answers ("catches, but flags too many"); S24o's question on the
   same answers was "partial" (16 caught, 12 flagged), and the two differ by one or two
   answers either way, no measurable difference. By Claude's post hoc, non-blind reading,
   on its misses the judge named the two points but misdescribed the clause or ignored a
   mismatch it had named. So this rewording didn't close the gap (22 answers can't show a small gain, so it
   isn't shown to be no better either). The other lever, what the judge is shown, was then
   [tried the same way](#more-shown-to-the-judge-tested-on-fresh-answers) (S24s, pre-registered,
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
   [pre-registered](docs/prereg-s24u-flag-labels.md) (S24u): an offline page shows the owner,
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
   ([`scripts/routed_hybrid.py`](scripts/routed_hybrid.py) →
   [`docs/results/routed-hybrid.json`](docs/results/routed-hybrid.json); computed on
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
   [measured](#a-bm25-weight-chosen-on-the-60-and-tested-on-the-40) on clause chunks: the 60
   chose weight 0, which is dense, with and without the reranker and for each language
   alone, and the 40 would have chosen the same. So there is no answer-level test of a BM25
   weight on clauses. Weights far below 0.25, and 512-word windows, were then
   [chosen on the 60 and tested on the 40 the same way](#bm25-weights-below-025-and-on-512-word-windows):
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

## License

MIT for the code ([LICENSE](LICENSE)). The law's text is in the public domain in Indonesia.
