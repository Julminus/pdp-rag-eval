# pdp-rag-eval

A bilingual (Indonesian and English) question-answering assistant over Indonesia's Personal
Data Protection Law, **UU No. 27 Tahun 2022 (UU PDP)**, with retrieval and generation
measured, not assumed. This first part turns the law into a clean, structured text and a
pgvector index; retrieval experiments, cited answers and an evaluation gate come next (see
[What's next](#whats-next)).

[![CI](https://github.com/Julminus/pdp-rag-eval/actions/workflows/ci.yml/badge.svg)](https://github.com/Julminus/pdp-rag-eval/actions/workflows/ci.yml)
![Python 3.11 | 3.12 | 3.13](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![pgvector](https://img.shields.io/badge/postgres-17%20%2B%20pgvector-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

> **Status:** session 1 of 6 (the text and the index). Not legal advice, now or later: a
> retrieval system over a statute can be wrong.

## Results

From [`docs/results/ingest-s19.json`](docs/results/ingest-s19.json), on one Windows 11 PC
with an RTX-class GPU (bge-m3 through Ollama, Postgres 17 with pgvector 0.8.1 in Docker).

| What | Number |
|---|---|
| The law, parsed | **76 articles (Pasal), 156 clauses (ayat)**, 16 chapters (BAB); every load checks the articles run 1 to 76 and each article's clauses 1 to n |
| Errors found in the transcription and corrected | **6**: 2 that change the numbering a citation relies on, 4 in the wording (below) |
| Structural chunks (one per clause) | 156: a header line plus the clause, whose text is 7 to 304 words (median 22); embedded in **1.45 s** (107.7 chunks/s) |
| Fixed windows, 256 and 512 words, 32 overlapping | 24 and 11 chunks, embedded in 0.29 s and 0.20 s |
| Index size (all three strategies, HNSW, 1,024 dimensions) | 2.85 MB |
| Tests | 33 (4 of them against a real pgvector), 97% branch coverage; 3 more with bge-m3 itself (opt-in) |

What it finds, before any tuning (`pdp-rag search`, structural chunks):

| Question | Top result | Right? |
|---|---|---|
| "How long does a controller have to notify a data breach?" (EN) | Pasal 46 ayat (1) | yes: written notice within 3 × 24 hours |
| "Data pribadi apa saja yang bersifat spesifik?" | Pasal 4 ayat (2) | yes |
| "What is the maximum fine for unlawfully collecting personal data?" (EN) | Pasal 67 ayat (1) | yes |
| "Apa saja hak subjek data pribadi?" | Pasal 8, then 6, then 15 ayat (1) | partly: the rights are Pasal 5 to 13; 8 and 6 are two of them, and 15 lists the exceptions to them |

Four questions are an anecdote, not a measurement; the next session builds a 60-question
golden set to measure retrieval properly (recall@k, MRR, nDCG).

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
```

- **Structural chunks** are one clause each, with a first line naming it and its chapter
  ("UU PDP Pasal 20 ayat (2) (BAB VI Kewajiban Pengendali ...)"), so whatever is retrieved
  is one citable unit. An article without numbered clauses is one chunk.
- **Fixed windows** cut the same text every 256 or 512 words, overlapping by 32, blind to
  the structure: the baseline the next sessions compare against. A window records every
  article it touches, so it can still be scored against gold articles.
- **Embeddings** are bge-m3 (multilingual, so an English question can find Indonesian
  text) through Ollama's `/api/embed`, cached on disk by model and text.
- **pgvector** holds every strategy in one table; re-ingesting a strategy replaces its rows
  in one transaction.

## Quickstart

Needs [uv](https://docs.astral.sh/uv/), Docker and [Ollama](https://ollama.com) with
`ollama pull bge-m3`.

```bash
uv sync
docker compose up -d --wait postgres      # Postgres 17 + pgvector on 127.0.0.1:5434
uv run pdp-rag ingest                     # the three chunkings, embedded and indexed
uv run pdp-rag search "Berapa denda maksimal untuk mengumpulkan data pribadi secara melawan hukum?"
uv run pdp-rag search "Can I ask a company to delete my data?" --strategy fixed-512
```

`make test` runs the tests with a fake embedder (no Ollama needed; CI does the same);
`make test-ollama` runs the three that call bge-m3. `pdp-rag fetch` re-downloads the text
from Wikisource; the corrections then tell you if the transcription changed under them.

## Design decisions and trade-offs

- **Wikisource, not the official PDF.** Retrieval over OCR errors would be measuring the
  OCR. The cost is trusting volunteers' transcription, which is why every article was
  cross-checked against the official scan, and why the corrections fail loudly if the
  page changes.
- **Corrections as data, not edits.** The committed text is exactly what Wikisource
  serves; the fixes sit in their own file with the reason for each. Re-fetching can't
  silently undo them, and anyone can audit them.
- **One clause per chunk.** A clause is the unit a lawyer cites, and the answers will cite
  it. Clauses are short (median 22 words), so a question can match a clause that only makes
  sense with its article; the next sessions measure whether the fixed windows' extra
  context does better.
- **pgvector, not a separate vector database.** 191 vectors fit anywhere; Postgres keeps the
  chunks, their metadata and the vectors in one place, and the later evaluation gate can
  query them with SQL.
- **Sizes in words.** bge-m3 splits Indonesian words into more than one token each, so a
  512-word window is several hundred tokens more than 512, still well inside its 8,192.

## Limits

- **Only the body of the law.** The elucidation (Penjelasan) is not in the index yet.
- **The law as enacted.** The Constitutional Court has ruled on UU PDP
  (Putusan MK No. 151/PUU-XXII/2024, listed on JDIH BPK); this project has not checked
  whether the ruling changes the meaning of any article.
- **Bilingual questions, monolingual text.** There is no official English text; English
  questions are answered from the Indonesian articles.

## How this was built

[Claude Code](https://claude.com/claude-code), Anthropic's coding agent running Claude Opus,
wrote this repository from a written plan (not in the repository), in a session started by
hand on the night of 2026-12-09, at the repository owner's request. Every commit carries a
`Co-Authored-By: Claude Opus 5.5` trailer and was made under the owner's git identity.

**What Claude wrote:** the code, the tests and this README. The cross-check of the
transcription was done by a Claude subagent reading the OCR against the transcription; the
one correction that adds a word (Pasal 4) was then checked by eye on the scanned page.

**What still needs a person:** a native speaker's and a lawyer's read of the corrections
and of the golden questions the next session writes.

## What's next

1. Dense, BM25 and hybrid (reciprocal rank fusion) retrieval, and a golden set of 60
   questions (30 Indonesian, 30 English) with their gold articles: recall@k, MRR, nDCG.
2. Answers that cite their articles ("[Pasal 20 ayat (2)]") and refuse when the context
   doesn't support an answer, scored with llm-evalkit.
3. The experiment matrix (chunking × retriever × reranker), an API and UI, and a CI gate
   that fails a change that lowers retrieval or faithfulness.

## License

MIT for the code ([LICENSE](LICENSE)). The law's text is in the public domain in Indonesia.
