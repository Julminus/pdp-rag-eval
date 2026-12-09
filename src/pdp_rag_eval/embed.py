"""Embeddings: bge-m3 through Ollama (default), or a deterministic fake for tests and CI.

Embeddings are cached on disk by model and text hash, so re-ingesting an unchanged text,
or a second chunking that shares chunks, costs nothing.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

DIM = 1024  # bge-m3's output size; the vector column is fixed to it
DEFAULT_MODEL = "bge-m3"
BATCH = 32


class Embedder(Protocol):
    name: str

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class OllamaEmbedder:
    def __init__(self, model: str = DEFAULT_MODEL, url: str | None = None) -> None:
        self.name = model
        self.url = (url or os.environ.get("OLLAMA_URL") or "http://127.0.0.1:11434").rstrip("/")

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), BATCH):
            body = json.dumps({"model": self.name, "input": list(texts[i : i + BATCH])}).encode()
            request = urllib.request.Request(
                f"{self.url}/api/embed", data=body, headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(request, timeout=300) as response:
                vectors = json.load(response)["embeddings"]
            if len(vectors) != len(texts[i : i + BATCH]) or any(len(v) != DIM for v in vectors):
                raise ValueError(f"{self.name} returned {len(vectors)} vectors, not {DIM}-wide")
            out += vectors
        return out


class FakeEmbedder:
    """Deterministic and offline: hashed word counts, normalized. Texts that share words
    are close, which is enough to test search plumbing, not retrieval quality."""

    name = "fake-hash"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            v = [0.0] * DIM
            for word in text.lower().split():
                v[int(hashlib.md5(word.encode()).hexdigest(), 16) % DIM] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            vectors.append([x / norm for x in v])
        return vectors


def cache_key(model: str, text: str) -> str:
    return hashlib.sha256(f"{model}\0{text}".encode()).hexdigest()


class CachedEmbedder:
    """Wraps an embedder with a JSON-lines cache: one {"key", "vector"} per line."""

    def __init__(self, inner: Embedder, path: Path) -> None:
        self.inner = inner
        self.name = inner.name
        self.path = path
        self.cache: dict[str, list[float]] = {}
        if path.exists():
            content = path.read_text(encoding="utf-8")
            if content and not content.endswith("\n"):  # a cut-off last line: end it, so the
                with path.open("a", encoding="utf-8", newline="\n") as f:  # next append is whole
                    f.write("\n")
            for line in content.splitlines():
                try:
                    row = json.loads(line)
                    self.cache[row["key"]] = row["vector"]
                except (ValueError, KeyError, TypeError):
                    continue  # a line cut off by a killed run: re-embed that text

    def key(self, text: str) -> str:
        return cache_key(self.name, text)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        missing = list(dict.fromkeys(t for t in texts if self.key(t) not in self.cache))
        if missing:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(missing), BATCH):  # saved batch by batch: a failure keeps the rest
            batch = missing[i : i + BATCH]
            vectors = self.inner.embed(batch)
            with self.path.open("a", encoding="utf-8", newline="\n") as f:
                for text, vector in zip(batch, vectors, strict=True):
                    self.cache[self.key(text)] = vector
                    f.write(json.dumps({"key": self.key(text), "vector": vector}) + "\n")
        return [self.cache[self.key(t)] for t in texts]


def make(name: str, cache_dir: Path | None = None) -> Embedder:
    inner: Embedder = FakeEmbedder() if name == FakeEmbedder.name else OllamaEmbedder(name)
    if cache_dir is None or isinstance(inner, FakeEmbedder):
        return inner
    return CachedEmbedder(inner, cache_dir / f"embeddings-{name.replace(':', '_')}.jsonl")
