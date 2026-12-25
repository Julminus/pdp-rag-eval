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
| Default setup (clause chunks, dense retrieval, qwen2.5:7b) | answers **43 of the 60** golden questions (0.72) with citations that all exist in the law and include an expected ("gold") article (4,096-token context; 0.73 at the matrix's 8,192); refuses **10 of 10** off-topic questions | [Answers](docs/studies.md#answers-with-citations-measured) |
| Retrieval | a gold article in the top 3 for **0.83** of the 60 (clause chunks, dense) | [Retrieval](docs/studies.md#retrieval-measured-on-60-questions) |
| 18 setups (chunking × retriever × reranker) | none significantly better than the default on 60 questions; all six 512-word-window setups answer significantly worse (0.40 to 0.55) | [Matrix](#the-experiment-matrix) |
| What faithfulness scores miss | **4 of the 5** worst answers scored 4 or 5 of 5 on faithfulness: faithful to their context, which was the wrong part of the law or the wrong chunk; code checks catch citations to clauses that don't exist, but not a real clause cited for the wrong point | [Five worst answers](docs/studies.md#where-it-goes-wrong-the-five-worst-answers) |
| Whole-article context and a cited-sentences prompt, each against the matrix's pick on 40 new questions written and committed first | "no detectable difference" for both (40 questions can't show a small gain) | [Details](docs/studies.md#both-on-40-new-questions-measured) |
| An LLM judge checking each cited clause against what the answer says (the wrong-point citations code can't catch), five pre-registered tests | **No version is recommended as a screen yet.** In sample it was "fit as a screen", on the threshold (caught **11 of 15** wrong-point citations); on 312 new answers it **did not replicate** (caught 14 of 23, at least 17 needed). Another judge, a revised question and more context didn't fix it: the last, on 426 fresh answers, caught **41 of 45** but flagged **32 of 190** fully correct answers (at most 19 allowed), and the original check did the same on those answers (41 of 45, 27 of 190) | [Each test](#the-citation-check-test-by-test) |

## How it works

```mermaid
flowchart LR
    W[Wikisource<br/>proofread HTML] -->|fetch: numbering<br/>rebuilt from lists| T[data/uu-27-2022.txt]
    C[corrections.json] --> P
    T --> P[law.parse<br/>76 Pasal, 156 clauses]
    P --> S[structural<br/>one chunk per clause]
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
timings. Only citations in square brackets are read: an article named any other way, like
"(Pasal 99)", is not checked and gets no mark. A link with `?q=...` asks on load.

## The experiment matrix

![hit@3 for every chunking and retriever, without and with the reranker](docs/img/matrix-s22.png)

Every chunking × retriever × reranker cell, 18 in all, measured twice on the 60 golden
questions: does retrieval put a gold article in the top 3, and does the generator
(qwen2.5:7b, graded by qwen2.5:14b) then answer with valid citations that include a gold
article? Five of the 18; the [full table, notes and tests](docs/studies.md#the-experiment-matrix)
are in `docs/studies.md`, and every raw results file is listed in
[`docs/results/README.md`](docs/results/README.md).

| Chunks / retriever | Reranker | hit@3 | Words in the top 5 | **Valid gold citation**¹ | Refused (of 60) | Faithfulness |
|---|---|---|---|---|---|---|
| clause / dense (the default) |  | 0.83 | 343 | 0.73 | 6 | 4.74 |
| **clause / dense** (the rule's pick) | **yes** | 0.88 | 339 | **0.75** | 9 | 4.76 |
| clause / bm25 |  | 0.32 | 282 | 0.27 | 38 | 4.59 |
| 256 words / dense | yes | 0.90 | 1,248 | 0.68 | 10 | 4.66 |
| 512 words / hybrid |  | 0.87 | 2,549 | 0.55 | 10 | 4.70 |

¹ Answered (not refused), every citation exists in the law, and one cites a gold article.
It checks citations, not whether the rest of the answer is right.

- **Retrieval scores don't predict answers across chunkings.** Leaving out plain BM25, 512-word
  windows find a gold article about as often as clauses with dense retrieval (0.80 to 0.90
  against 0.83 to 0.88) but answer worse (0.47 to 0.55).
- **The pick is the best of 18 on the questions it was chosen on**, so expect less on new
  ones. Its rule was committed before any cell's scores were printed. It beats the default by
  one question (45 against 44 of 60, p = 1.0), so the project departs from it and runs without
  the reranker, which needs torch and a GPU.
- **BM25 can't cross languages.** On clauses it finds a gold article in the top 3 for 0.03 of
  the English questions and 0.60 of the Indonesian ones; bge-m3 does 0.83 on each.

## Where it goes wrong

17 of the 60 default answers miss a valid gold citation. Claude read all 17 against the law
and picked the five most likely to mislead:
[what each said, what the law says, and why](docs/studies.md#where-it-goes-wrong-the-five-worst-answers).

- **Faithful to the context is not right about the law.** The judge gave four of the five a
  faithfulness of 4 or 5. Three are retrieval misses, one chose the wrong neighbour with the
  right clause in its context, and one is both.
- **A real clause for the wrong point passes every code check.** Asked what a company must
  tell people when it asks for consent, the model cited Pasal 22 ayat (4), on the request's
  form; the seven items are in Pasal 21 ayat (1).

## The studies

Each change below was tested by a rule committed before its answers or scores existed (exact
McNemar tests, question by question).
[`docs/preregistrations.md`](docs/preregistrations.md) lists all 18 pre-registered tests, nulls
and wrong expectations included, and says where git and GitHub can show which came first.
"The 40" are held-out questions, written by Claude and committed before any model saw them; 40
questions can't show a small gain. **No study changed the default.**

| Question | Result | Verdict by its rule | Details |
|---|---|---|---|
| Ask the model to compare the excerpts first (`--compare`)? | 41 against 44 of 60 valid gold citations, p = 0.375 | no detectable difference | [Two fixes](docs/studies.md#two-fixes-for-the-wrong-point-citations-measured) |
| Show each clause with the rest of its article (`--neighbours`)? | 49 against 44 of 60, p = 0.125; on the 40, with the reranker, 30 against 29, p = 1.0 | no detectable difference, twice | [On the 60](docs/studies.md#two-fixes-for-the-wrong-point-citations-measured), [on the 40](docs/studies.md#both-on-40-new-questions-measured) |
| Ask for full sentences (`--sentences`)? | full answers 48 to 56, p = 0.008, but two of the gains were correct refusals turned into wrong answers, and valid gold citation 44 to 39 (not significant) | better, but not recommended | [Full sentences](docs/studies.md#a-prompt-that-asks-for-full-sentences-measured) |
| Full sentences that keep their bracketed citation (`--cited-sentences`)? | full answers 36 against 32 of 40, p = 0.125; two of the four gains were again lost refusals | no detectable difference | [On the 40](docs/studies.md#both-on-40-new-questions-measured) |
| A BM25 weight in the hybrid, chosen on the 60? | clauses: of 0 to 1 in steps of 0.25, the 60 chose 0, which is dense | nothing to test against dense | [BM25 weight](docs/studies.md#a-bm25-weight-chosen-on-the-60-and-tested-on-the-40) |
| Smaller weights, and 512-word windows? | without the reranker the 60 chose 0.1 and 0.75; each tied dense on the 40 (33 and 33, 36 and 36), which left too few misses for a gain to reach the registered level | no answer-level test | [Low weights](docs/studies.md#bm25-weights-below-025-and-on-512-word-windows) |
| Read `[Pasal 10]`, or `[Pasal 1 ayat 10]`, for definition 10 as Pasal 1? (saved answers, some read before the rule) | 11 and 34 of 1,760 saved answers change, all to a valid gold citation; 5 of the 34 name the wrong definition | no detectable difference in any run; opt-in | [By number](docs/studies.md#pasal-1-cited-by-its-definition-number-read-as-pasal-1), [as a clause](docs/studies.md#pasal-1-cited-with-its-definition-number-as-a-clause-read-as-pasal-1) |
| Ask for `[Pasal 1]` on a definition (`--cite-pasal-1`)? | 2 gained, 0 lost on the 8 definition questions, p = 0.5 | no detectable difference | [Definition prompt](docs/studies.md#a-prompt-that-asks-for-pasal-1-on-a-definition-measured) |
| Calibrate refusal, against a placebo sentence of the same length (`--calibrate-refusal`)? | both refused the same 3 of the 87 questions with the gold clause shown, p = 1.0 | no detectable difference | [Refusal](docs/studies.md#a-prompt-that-calibrates-refusal-against-a-control-sentence-measured) |

### The citation check, test by test

Can an LLM judge catch the wrong-point citations that code can't, by reading each cited clause
from the law against what the answer says? Five pre-registered tests; the bar is a registered share
of the wrong citations caught (11/15, then the slightly stricter 17/23 in S24r and S24s) and at most
10% of the answers the code checks call fully correct flagged. **No version is recommended as a screen yet.**

| Test | Wrong-point citations caught | Fully correct answers flagged | Registered verdict |
|---|---|---|---|
| S24o: [the check, on known cases](docs/citation-check.md#a-check-of-what-an-answer-says-measured) (in sample) | 11 of 15 (11 needed) | 15 of 172 | "fit as a screen", on the threshold |
| S24p: [the same check on 312 new answers](docs/citation-check.md#the-same-check-on-answers-nobody-had-read-measured) | 14 of 23 (17 needed) | 12 of 178 | "partial": **did not replicate** |
| S24q: [gemma3:12b as the judge](docs/citation-check.md#the-same-check-with-another-judge-measured), the same 312 answers | 6 of 23 (17 needed) | 2 of 178 | "misses" |
| S24r: [a revised question](docs/citation-check.md#a-revised-question-for-the-check-tested-on-fresh-answers), 297 fresh answers | 17 of 22 (17 needed) | 13 of 113 (at most 11) | "catches, but flags too many correct answers" |
| S24s: [more shown to the judge](docs/citation-check.md#more-shown-to-the-judge-tested-on-fresh-answers), 426 fresh answers | 41 of 45 (34 needed) | 32 of 190 (at most 19) | "catches, but flags too many correct answers" |

On the same fresh answers, the original check couldn't be told apart from either of the last two
(16 of 22 and 12 of 113; 41 of 45 and 27 of 190). Claude picked the first test's 15 wrong citations
by reading the answers; from the second test on, code picks them (answers citing real clauses but no
gold article, or any clause on an unanswerable question). An answer the code checks call fully
correct can still be wrong, so a flag on one isn't always a false alarm; no person has labelled the
flags yet ([S24u, registered, waiting for the owner](docs/prereg-s24u-flag-labels.md)).

## The evaluation gate

Every push re-scores a regression subset in CI: 20 golden and the 10 unanswerable questions,
through the default setup, replayed from recorded model calls in [`gate/`](gate/), so it needs no
GPU and no Ollama. It fails when any measure differs from
[`gate/recorded.json`](gate/recorded.json), up or down, or when a change makes a prompt that
wasn't recorded. It catches a code change that moves one of its six measures; it doesn't measure
whether citations were retrieved, and it can't catch a model that got worse, which needs a
re-record. [How it records, its floors and its numbers](docs/evaluation-gate.md).

The tests run in CI too: 301 pass with pgvector at `eec4309`, with 94% branch coverage.

## The law's text

The official PDF's text layer is OCR full of errors, so the text comes from Indonesian
Wikisource's proofread transcription. A cross-check by a Claude subagent against the official
scan's OCR found six places where the transcription differs from the law, two of which would have
made an answer cite the wrong point. They are fixed as data, each with its evidence, in
[`corrections.json`](src/pdp_rag_eval/corrections.json); no native speaker or lawyer has read them.
[The six, and what one of them does to retrieval](docs/law-text.md#the-text-and-the-six-corrections).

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
  (17 of 60), and some wrong answers read as confident. Every citation should be checked against
  the law; the page marks the ones that don't exist or weren't retrieved, but it can't tell a
  real clause cited for the wrong point, and no judge's check of that is recommended yet
  ([the citation check](#the-citation-check-test-by-test)).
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
  text the assistant answers from are superseded: when a data protection officer is required
  (Pasal 53 ayat (1), by a Constitutional Court ruling of 2025-07-30) and the maximum criminal
  fines (Pasal 67 and 68, by UU No. 1 Tahun 2026, since 2026-01-02). An answer that repeats the
  old wording is right about this corpus and wrong about today's law; the scores here measure
  only the first. The implementing regulation (PP No. 33 Tahun 2026, reported to take effect on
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
the commit messages. Commits are made under the owner's git identity and carry a
`Co-Authored-By` trailer naming the Claude model, except the data commits that the citation
check's scripts made.

**What Claude wrote:** the code, the tests, this README (the failure analysis included,
read against the law's text) and the 10 unanswerable questions. The cross-check of the
transcription was done by a Claude subagent reading the OCR against the transcription; the
one correction that adds a word (Pasal 4) was then checked by eye on the scanned page.

The studies above, and the audits of them, came from later sessions (2026-12-11 to 2026-12-21).
[`docs/build-log.md`](docs/build-log.md) has them one by one: the commits, what each fresh Claude
review found and what changed, including counts in this README that were wrong and are corrected,
and where no reviewer had read a registration before it was pushed.

**What still needs a person:** a native speaker's and a lawyer's read of the corrections
and of the golden questions, which a Claude subagent wrote (each gold clause and quote is
checked against the law by code, and two more subagents read all 60 and added gold
articles to four questions; whether each gold is the *right* answer is a legal reading no person has
checked).

## What's next

1. **A person's labels for the citation check's flags.** The page and the analysis are built and
   [pre-registered](docs/prereg-s24u-flag-labels.md), waiting for the owner; nothing is labelled.
2. **Unanswerable questions inside the law's topic**, written and reviewed by a person before
   looking at answers. The 10 used so far are all off-topic.
3. **A lawyer's and a native speaker's read of the golden set.**

No prompt sentence tested so far fixed refusal, and no BM25 weight earned an answer-level test.
What was tried, and why each next step was chosen, is in the
[build log](docs/build-log.md#whats-next-as-the-readme-had-it-until-2026-12-25).

## License

MIT for the code ([LICENSE](LICENSE)). The law's text is in the public domain in Indonesia.
