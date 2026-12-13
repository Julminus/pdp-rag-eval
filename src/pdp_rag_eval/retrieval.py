"""Three retrievers over one chunking: dense (bge-m3 in pgvector), BM25 (words), and hybrid
(reciprocal rank fusion of the two).

BM25 is written out here rather than taken from a library: it is twenty lines, and the
tokenizer is the part that matters (lowercase letters and digits, nothing removed), so it
is better visible than configured. It knows only the words of the text, so an English
question finds little in Indonesian articles; that is one of the things the evaluation
measures, not a bug to hide.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from pdp_rag_eval import store
from pdp_rag_eval.chunking import Chunk
from pdp_rag_eval.embed import Embedder

RETRIEVERS = ("dense", "bm25", "hybrid")
RRF_K = 60  # the constant from Cormack et al. (2009); it damps the weight of top ranks
DEPTH = 50  # how deep each list goes into the fusion


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class BM25:
    def __init__(self, chunks: Sequence[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = list(chunks)
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(c.text)) for c in self.chunks]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lengths) / max(len(self.docs), 1)
        df = Counter(word for d in self.docs for word in d)
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def scores(self, query: str) -> list[float]:
        terms = tokenize(query)
        out = []
        for doc, length in zip(self.docs, self.lengths, strict=True):
            s = 0.0
            for t in terms:
                tf = doc.get(t, 0)
                if tf:
                    norm = tf + self.k1 * (1 - self.b + self.b * length / self.avg)
                    s += self.idf[t] * tf * (self.k1 + 1) / norm
            out.append(s)
        return out

    def search(self, query: str, k: int) -> list[store.Hit]:
        scored = sorted(enumerate(self.scores(query)), key=lambda x: (-x[1], x[0]))
        return [_hit(self.chunks[i], s) for i, s in scored[:k] if s > 0]


def _hit(c: Chunk, score: float) -> store.Hit:
    return store.Hit(c.citation, c.pasals, c.ayat, c.text, score)


def rrf(
    rankings: Sequence[Sequence[store.Hit]],
    k: int,
    rrf_k: int = RRF_K,
    weights: Sequence[float] | None = None,
) -> list[store.Hit]:
    """Reciprocal rank fusion: each list adds weight / (rrf_k + rank) to a chunk's score
    (every weight 1 unless given)."""
    score: dict[tuple[str, str], float] = {}
    first: dict[tuple[str, str], store.Hit] = {}
    weights = [1.0] * len(rankings) if weights is None else weights
    for ranking, weight in zip(rankings, weights, strict=True):
        for rank, hit in enumerate(ranking, start=1):
            key = (hit.citation, hit.text)
            score[key] = score.get(key, 0.0) + weight / (rrf_k + rank)
            first.setdefault(key, hit)
    ordered = sorted(score, key=lambda key: -score[key])
    return [_with_score(first[key], score[key]) for key in ordered[:k]]


def _with_score(hit: store.Hit, score: float) -> store.Hit:
    return store.Hit(hit.citation, hit.pasals, hit.ayat, hit.text, score)


@dataclass
class Retriever:
    """Retrieval over one strategy's chunks; dense search reads the pgvector index, which
    must hold the same chunks (`pdp-rag ingest`)."""

    strategy: str
    chunks: Sequence[Chunk]
    embedder: Embedder
    url: str | None = None
    bm25_weight: float = 1.0  # BM25's weight in the hybrid's fusion; dense's is 1

    def __post_init__(self) -> None:
        self.bm25 = BM25(self.chunks)

    def search(self, query: str, retriever: str, k: int = 10) -> list[store.Hit]:
        if retriever == "bm25":
            return self.bm25.search(query, k)
        vector = self.embedder.embed([query])[0]
        dense = store.search(vector, self.strategy, self.embedder.name, max(k, DEPTH), self.url)
        if retriever == "dense":
            return dense[:k]
        if retriever == "hybrid":
            bm25 = self.bm25.search(query, DEPTH)
            return rrf([dense, bm25], k, weights=(1.0, self.bm25_weight))
        raise ValueError(f"unknown retriever {retriever!r}; known: {', '.join(RETRIEVERS)}")
