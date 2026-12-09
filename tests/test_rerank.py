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
