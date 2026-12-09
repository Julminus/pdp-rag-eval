from __future__ import annotations

import io
import json
import math
from pathlib import Path
from typing import Any

import pytest

from pdp_rag_eval import embed


def test_fake_is_deterministic_and_normalized() -> None:
    e = embed.FakeEmbedder()
    a, b, c = e.embed(["data pribadi", "data pribadi", "kucing"])
    assert a == b != c
    assert math.isclose(sum(x * x for x in a), 1.0)
    assert len(a) == embed.DIM


class Counting:
    name = "counting"

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, texts: Any) -> list[list[float]]:
        self.calls.append(list(texts))
        return [[float(len(t))] * embed.DIM for t in texts]


def test_cache_embeds_each_text_once(tmp_path: Path) -> None:
    inner = Counting()
    cached = embed.CachedEmbedder(inner, tmp_path / "c.jsonl")
    assert cached.embed(["a", "bb", "a"])[1][0] == 2.0
    cached.embed(["bb", "ccc"])
    assert inner.calls == [["a", "bb"], ["ccc"]]
    again = embed.CachedEmbedder(Counting(), tmp_path / "c.jsonl")  # read back from disk
    assert again.embed(["ccc"])[0][0] == 3.0
    assert again.inner.calls == []  # type: ignore[attr-defined]


class FakeResponse(io.BytesIO):
    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def test_ollama_batches_and_checks_the_width(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[dict[str, Any]] = []

    def urlopen(request: Any, timeout: float) -> FakeResponse:
        body = json.loads(request.data)
        sent.append(body)
        return FakeResponse(
            json.dumps({"embeddings": [[0.0] * embed.DIM for _ in body["input"]]}).encode()
        )

    monkeypatch.setattr(embed.urllib.request, "urlopen", urlopen)
    vectors = embed.OllamaEmbedder("bge-m3", "http://x").embed([str(i) for i in range(40)])
    assert len(vectors) == 40
    assert [len(b["input"]) for b in sent] == [32, 8]
    assert sent[0]["model"] == "bge-m3"
    monkeypatch.setattr(
        embed.urllib.request,
        "urlopen",
        lambda r, timeout: FakeResponse(b'{"embeddings": [[1.0, 2.0]]}'),
    )
    with pytest.raises(ValueError, match="not 1024-wide"):
        embed.OllamaEmbedder().embed(["x"])


def test_make(tmp_path: Path) -> None:
    assert isinstance(embed.make("fake-hash", tmp_path), embed.FakeEmbedder)
    assert isinstance(embed.make("bge-m3", tmp_path), embed.CachedEmbedder)
    assert isinstance(embed.make("bge-m3"), embed.OllamaEmbedder)


def test_a_cut_off_cache_line_is_skipped(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    cached = embed.CachedEmbedder(Counting(), path)
    cached.embed(["a", "bb"])
    path.write_text(path.read_text(encoding="utf-8") + '{"key": "trunc', encoding="utf-8")
    again = embed.CachedEmbedder(Counting(), path)
    assert again.embed(["a", "bb"])[1][0] == 2.0  # both still served, nothing re-embedded
    assert again.inner.calls == []  # type: ignore[attr-defined]


def test_the_cache_keeps_finished_batches_when_one_fails(tmp_path: Path) -> None:
    class FailsSecond(Counting):
        def embed(self, texts: Any) -> list[list[float]]:
            if self.calls:
                raise OSError("Ollama went away")
            return super().embed(texts)

    cached = embed.CachedEmbedder(FailsSecond(), tmp_path / "c.jsonl")
    with pytest.raises(OSError, match="went away"):
        cached.embed([str(i) for i in range(40)])  # 2 batches: 32, then 8
    assert len(embed.CachedEmbedder(Counting(), tmp_path / "c.jsonl").cache) == 32


def test_a_cut_off_line_does_not_swallow_the_next_record(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    embed.CachedEmbedder(Counting(), path).embed(["a"])
    path.write_text(path.read_text(encoding="utf-8") + '{"key": "trunc', encoding="utf-8")
    embed.CachedEmbedder(Counting(), path).embed(["bb"])  # appended after the cut-off line
    fresh = embed.CachedEmbedder(Counting(), path)
    assert fresh.embed(["a", "bb"])[1][0] == 2.0
    assert fresh.inner.calls == []  # type: ignore[attr-defined]
