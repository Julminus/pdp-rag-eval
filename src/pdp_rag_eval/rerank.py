"""A second pass over the retriever's candidates: a cross-encoder reads the question and
each chunk together and scores how well the chunk answers it.

bge-reranker-v2-m3 is multilingual like bge-m3, so an English question can be scored
against an Indonesian clause. It runs on the GPU through sentence-transformers (the
optional `rerank` extra: `uv sync --extra rerank`); everything else in the project works
without it, and the tests use a word-overlap stand-in.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any, Protocol

from pdp_rag_eval.store import Hit

MODEL = "BAAI/bge-reranker-v2-m3"
CANDIDATES = 20  # how many of the retriever's results the reranker reorders


class Reranker(Protocol):
    name: str

    def scores(self, query: str, texts: Sequence[str]) -> list[float]: ...


class CrossEncoderReranker:
    def __init__(self, model: str = MODEL) -> None:
        try:
            import torch
            from sentence_transformers import CrossEncoder
        except ImportError as exc:  # pragma: no cover - depends on the install
            raise ValueError("the reranker needs the extra: uv sync --extra rerank") from exc
        cuda = torch.cuda.is_available()
        kwargs: dict[str, Any] = {"torch_dtype": torch.float16} if cuda else {}
        self.name = model
        self.model = CrossEncoder(model, device="cuda" if cuda else "cpu", model_kwargs=kwargs)
        self.scores("warm-up", ["the first call compiles GPU kernels, about 15 s"])  # not timed

    def scores(self, query: str, texts: Sequence[str]) -> list[float]:  # pragma: no cover
        out = self.model.predict([(query, t) for t in texts], batch_size=32)
        return [float(x) for x in out]


class OverlapReranker:
    """For tests: the share of the question's words that occur in the chunk."""

    name = "fake-overlap"

    def scores(self, query: str, texts: Sequence[str]) -> list[float]:
        words = set(re.findall(r"\w+", query.lower()))
        return [len(words & set(re.findall(r"\w+", t.lower()))) / max(len(words), 1) for t in texts]


def make(name: str) -> Reranker:
    return OverlapReranker() if name == OverlapReranker.name else CrossEncoderReranker(name)


def rerank(reranker: Reranker, query: str, hits: Sequence[Hit], k: int) -> list[Hit]:
    """The k best of `hits` by the reranker's score (ties keep the retriever's order)."""
    if not hits:
        return []
    scores = reranker.scores(query, [h.text for h in hits])
    order = sorted(range(len(hits)), key=lambda i: -scores[i])
    return [
        Hit(hits[i].citation, hits[i].pasals, hits[i].ayat, hits[i].text, scores[i])
        for i in order[:k]
    ]
