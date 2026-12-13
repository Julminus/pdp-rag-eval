"""Fill the reranker's score cache for a question set, in a process of its own, so that the
`pdp-rag generate --rerank` runs after it read every score from disk and never load torch
(torch's ~4.5 GB of committed memory and the 14B judge's together passed this PC's limit in
S24f). Retrieval only: no generator, no judge. It retrieves as `generate` does by default
(clause chunks, dense, k = 5, the golden and unanswerable questions); a run with other
settings would miss the cache and load torch again (correct, but without the memory fix).

    uv run --extra rerank python scripts/rerank_cache.py data/golden/heldout.yaml data/cache/s24f
"""

from __future__ import annotations

import sys
from pathlib import Path

from pdp_rag_eval import chunking, cli, embed, evaluate, generate, law, rerank, retrieval


def main(
    golden: Path = cli.DEFAULT_GOLDEN,
    cache: Path = cli.DEFAULT_CACHE,
    model: str = rerank.MODEL,
    embedder: str = embed.DEFAULT_MODEL,
    database_url: str | None = None,
) -> int:
    pasals = law.load(cli.DEFAULT_TEXT)
    questions = [q.question for q in evaluate.load_questions(golden, pasals)]
    questions += [u.question for u in generate.load_unanswerable(cli.DEFAULT_UNANSWERABLE)]
    chunks = chunking.chunk(pasals, "structural")
    r = retrieval.Retriever("structural", chunks, embed.make(embedder, cache), database_url)
    reranker = rerank.make(model, cache)
    for q in questions:
        cli._retrieve(r, reranker, q, "dense", 5)
    return len(questions)


if __name__ == "__main__":
    print(main(*map(Path, sys.argv[1:3])), "questions reranked")
