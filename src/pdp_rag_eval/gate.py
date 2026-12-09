"""The evaluation gate: a fixed regression subset, re-scored on every change from recorded
model calls, failing when a measure drops below its floor.

What is recorded (by `pdp-rag gate --record`, with the real models):
- bge-m3's vectors for every clause chunk and every subset question
  (`gate/embeddings-bge-m3.jsonl.gz`, rounded to 4 decimals to keep the file small; the
  gate's numbers are measured on the rounded vectors, so they are self-consistent);
- the generator's and the judge's replies (`gate/evalkit/`, llm-evalkit's reply cache,
  keyed by model, settings and the exact prompt).

Replaying them needs no GPU and no Ollama, so CI runs the gate on every push; the replay
never calls a model, even where Ollama is running. A change that alters a chunk, a question,
the retrieved context or a prompt asks for something that wasn't recorded and fails with
"re-record"; a change in the checks or the scoring changes a measure, and any change from
`gate/recorded.json` fails (the replay is deterministic, so equal is the only pass). The
floors (`gate/floors.json`) judge a re-recording: a new model, prompt or setup may move the
measures, but not below them.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pdp_rag_eval.embed import Embedder, cache_key

GATE = Path("gate")
EMBEDDINGS = GATE / "embeddings-bge-m3.jsonl.gz"
FLOORS = GATE / "floors.json"
RECORDED = GATE / "recorded.json"
OLLAMA = "http://127.0.0.1:11434"  # part of every recorded reply's cache key
EVERY = 3  # every third golden question: 20 of 60, 10 Indonesian and 10 English


def subset(items: Sequence[Any]) -> list[Any]:
    return list(items[::EVERY])


class ReplayEmbedder:
    """Recorded bge-m3 vectors; anything not recorded is an error, never a model call."""

    name = "bge-m3"

    def __init__(self, path: Path = EMBEDDINGS) -> None:
        self.vectors: dict[str, list[float]] = {}
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                self.vectors[row["key"]] = row["vector"]

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        missing = [t for t in texts if cache_key(self.name, t) not in self.vectors]
        if missing:
            raise ValueError(
                f"{len(missing)} text(s) weren't recorded for the gate, e.g. "
                f"{missing[0][:60]!r}; re-record with `pdp-rag gate --record`"
            )
        return [self.vectors[cache_key(self.name, t)] for t in texts]


def record_embeddings(texts: Sequence[str], source: Embedder, path: Path = EMBEDDINGS) -> int:
    """Embed `texts` with the real model and write them, rounded, for replay."""
    if source.name != ReplayEmbedder.name:
        raise ValueError(f"the gate replays {ReplayEmbedder.name}, not {source.name}")
    unique = list(dict.fromkeys(texts))
    vectors = source.embed(unique)
    path.parent.mkdir(parents=True, exist_ok=True)
    # no time or file name in the header: an unchanged recording is a byte-identical file
    with (
        path.open("wb") as raw,
        gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz,
    ):
        for text, vector in zip(unique, vectors, strict=True):
            row = {"key": cache_key(source.name, text), "vector": [round(x, 4) for x in vector]}
            gz.write((json.dumps(row) + "\n").encode("utf-8"))
    return len(unique)


def changed(measures: dict[str, Any], recorded: dict[str, Any]) -> list[str]:
    """Every measure that differs from the recording, up or down."""
    return [
        f"{name} is {measures.get(name)}, recorded {value} (if intended, re-record)"
        for name, value in recorded.items()
        if measures.get(name) != value
    ]


def check(measures: dict[str, Any], floors: dict[str, float]) -> list[str]:
    """The measures below their floor (a missing measure fails too)."""
    failed = []
    for name, floor in floors.items():
        value = measures.get(name)
        if value is None or value < floor:
            failed.append(f"{name} {value} < {floor}")
    return failed
