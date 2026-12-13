"""A second pass over the retriever's candidates: a cross-encoder reads the question and
each chunk together and scores how well the chunk answers it.

bge-reranker-v2-m3 is multilingual like bge-m3, so an English question can be scored
against an Indonesian clause. It runs on the GPU through sentence-transformers (the
optional `rerank` extra: `uv sync --extra rerank`); everything else in the project works
without it, and the tests use a word-overlap stand-in.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

from pdp_rag_eval.embed import cache_key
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


class CachedReranker:
    """Scores cached on disk, one {"key", "score"} per line, and the model loaded only on a
    miss: a run whose scores an earlier process made never loads torch, whose ~4.5 GB of
    committed memory plus the 14B judge's passed this PC's limit (S24f)."""

    def __init__(self, name: str, path: Path) -> None:
        self.name = name
        self.path = path
        self.inner: Reranker | None = None
        self.cache: dict[str, float] = {}
        if path.exists():
            content = path.read_text(encoding="utf-8")
            if content and not content.endswith("\n"):  # a cut-off last line: end it first
                with path.open("a", encoding="utf-8", newline="\n") as f:
                    f.write("\n")
            for line in content.splitlines():
                try:
                    row = json.loads(line)
                    self.cache[row["key"]] = float(row["score"])
                except (ValueError, KeyError, TypeError):
                    continue  # a line cut off by a killed run: score that pair again

    def key(self, query: str, text: str) -> str:
        # shortcut: the key leaves out device and dtype (GPU fp16 and CPU fp32 scores would
        # mix); give each its own cache dir until one run needs both
        return cache_key(self.name, f"{query}\0{text}")

    def scores(self, query: str, texts: Sequence[str]) -> list[float]:
        missing = list(dict.fromkeys(t for t in texts if self.key(query, t) not in self.cache))
        if missing:
            self.inner = self.inner or make(self.name)
            fresh = self.inner.scores(query, missing)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as f:
                for text, score in zip(missing, fresh, strict=True):
                    self.cache[self.key(query, text)] = score
                    f.write(json.dumps({"key": self.key(query, text), "score": score}) + "\n")
        return [self.cache[self.key(query, t)] for t in texts]


def make(name: str, cache_dir: Path | None = None) -> Reranker:
    if cache_dir is not None:
        safe = name.replace("/", "_").replace(":", "_")
        return CachedReranker(name, cache_dir / f"rerank-{safe}.jsonl")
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
