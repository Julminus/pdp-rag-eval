from __future__ import annotations

import json
from pathlib import Path

import pytest

from pdp_rag_eval import cli, rerank
from pdp_rag_eval.store import Hit

from .conftest import TEXT


def hit(cite: str, text: str, score: float = 0.5) -> Hit:
    return Hit(cite, (int(cite.split()[1]),), None, text, score)


def test_rerank_orders_by_the_rerankers_score_and_keeps_ties_in_order() -> None:
    hits = [hit("Pasal 1", "nothing here"), hit("Pasal 2", "breach notice"), hit("Pasal 3", "x")]
    out = rerank.rerank(rerank.OverlapReranker(), "breach notice", hits, 2)
    assert [h.citation for h in out] == ["Pasal 2", "Pasal 1"]  # 1 before 3: a tie, kept
    assert out[0].score == 1.0
    assert rerank.rerank(rerank.OverlapReranker(), "q", [], 5) == []


def test_make_picks_the_fake_by_name() -> None:
    assert isinstance(rerank.make("fake-overlap"), rerank.OverlapReranker)


def test_the_cache_loads_the_model_only_on_a_miss(tmp_path: Path) -> None:
    cached = rerank.make("fake-overlap", tmp_path)
    assert isinstance(cached, rerank.CachedReranker)
    assert cached.name == "fake-overlap"
    first = cached.scores("breach notice", ["breach notice", "x", "breach notice"])
    assert first == [1.0, 0.0, 1.0]
    lines = (tmp_path / "rerank-fake-overlap.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2  # each pair once
    with (tmp_path / "rerank-fake-overlap.jsonl").open("a", encoding="utf-8") as f:
        f.write('{"key": "cut-off')  # a line a killed run left half-written
    again = rerank.make("fake-overlap", tmp_path)
    assert isinstance(again, rerank.CachedReranker)
    assert again.scores("breach notice", ["x", "breach notice"]) == [0.0, 1.0]
    assert again.inner is None  # every score from disk: no model loaded
    # the same text for another question is another pair
    assert again.scores("x", ["x"]) == [1.0]
    assert again.inner is not None
    assert rerank.make("fake-overlap", tmp_path).cache == again.cache  # appended whole


@pytest.mark.postgres
def test_evaluate_adds_a_reranked_run_of_each_retriever(empty_db: str, tmp_path: Path) -> None:
    common = ["--embedder", "fake-hash", "--database-url", empty_db, "--cache", str(tmp_path)]
    assert cli.main(["ingest", "--strategies", "structural", "--text", str(TEXT), *common]) == 0
    out = tmp_path / "m.json"
    args = ["evaluate", "--strategies", "structural", "--retrievers", "bm25", "dense"]
    assert cli.main([*args, "--rerank", "fake-overlap", "--out", str(out), *common]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["reranker"] == "fake-overlap"
    assert list(report["results"]) == [
        "structural/bm25",
        "structural/bm25+rerank",
        "structural/dense",
        "structural/dense+rerank",
    ]
    assert all(r["ms_per_question"] >= 0 for r in report["results"].values())
    # the reranked run reorders the same retriever's candidates: some top 5 differ
    plain = report["results"]["structural/dense"]["questions"]
    reranked = report["results"]["structural/dense+rerank"]["questions"]
    assert any(plain[q]["top5"] != reranked[q]["top5"] for q in plain)


class Ranked:
    """A retriever stub: 25 chunks, the one about breaches at rank 15."""

    def __init__(self) -> None:
        self.asked: list[int] = []

    def search(self, query: str, name: str, k: int) -> list[Hit]:
        self.asked.append(k)
        hits = [hit(f"Pasal {i}", f"filler {i}") for i in range(1, 26)]
        hits[14] = hit("Pasal 15", "breach notice within three days")
        return hits[:k]


def test_the_reranker_reads_20_candidates_so_rank_15_can_reach_the_top() -> None:
    r = Ranked()
    out = cli._retrieve(r, rerank.OverlapReranker(), "breach notice", "dense", 5)  # type: ignore[arg-type]
    assert rerank.CANDIDATES == 20
    assert r.asked == [20]
    assert out[0].citation == "Pasal 15"
    assert len(out) == 5
    plain = cli._retrieve(r, None, "breach notice", "dense", 5)  # type: ignore[arg-type]
    assert "Pasal 15" not in [h.citation for h in plain]
