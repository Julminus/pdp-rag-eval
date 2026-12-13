from __future__ import annotations

import math
from pathlib import Path

import pytest

from pdp_rag_eval import chunking, embed, evaluate, law, retrieval, store
from pdp_rag_eval.chunking import Chunk
from pdp_rag_eval.store import Hit


def chunk(i: int, text: str, pasals: tuple[int, ...] = (1,)) -> Chunk:
    return Chunk("t", i, text, pasals, None, f"Pasal {pasals[0]}")


def test_bm25_by_hand() -> None:
    docs = [chunk(0, "data pribadi data"), chunk(1, "kucing"), chunk(2, "data")]
    bm = retrieval.BM25(docs, k1=1.5, b=0.75)
    # idf(data) = ln(1 + (3 - 2 + .5) / (2 + .5)); doc 0: tf 2, length 3, average 5/3
    idf = math.log(1 + 1.5 / 2.5)
    norm = 2 + 1.5 * (1 - 0.75 + 0.75 * 3 / (5 / 3))
    assert bm.scores("data")[0] == pytest.approx(idf * 2 * 2.5 / norm)
    assert bm.scores("Data, DATA!") == bm.scores("data data")  # case and punctuation
    # The one-word document wins: BM25 normalizes by length (1.22 against 1.14 here),
    # and the document without the word is left out rather than returned with 0.
    assert [h.text for h in bm.search("data", 5)] == ["data", "data pribadi data"]
    assert bm.search("anjing", 5) == []


def test_rrf_by_hand() -> None:
    a, b, c = (Hit(f"Pasal {n}", (n,), None, f"t{n}", 0.0) for n in (1, 2, 3))
    fused = retrieval.rrf([[a, b], [b, c]], k=3, rrf_k=60)
    assert [h.citation for h in fused] == ["Pasal 2", "Pasal 1", "Pasal 3"]
    assert fused[0].score == pytest.approx(1 / 62 + 1 / 61)
    assert fused[1].score == pytest.approx(1 / 61)
    # A weight scales a list's share of the score.
    half = retrieval.rrf([[a, b], [b, c]], k=3, rrf_k=60, weights=(1.0, 0.5))
    assert [h.citation for h in half] == ["Pasal 2", "Pasal 1", "Pasal 3"]
    assert half[0].score == pytest.approx(1 / 62 + 0.5 / 61)
    # b, second in the first list and first in the second, overtakes a from a weight of 1/62.
    assert [h.citation for h in retrieval.rrf([[a, b], [b]], k=2, weights=(1.0, 0.25))] == [
        "Pasal 2",
        "Pasal 1",
    ]
    assert [h.citation for h in retrieval.rrf([[a, b], [b]], k=2, weights=(1.0, 0.01))] == [
        "Pasal 1",
        "Pasal 2",
    ]
    # At weight 0 the fusion is the first list's order, whatever the second says.
    zero = retrieval.rrf([[a, b], [c, b]], k=3, rrf_k=60, weights=(1.0, 0.0))
    assert [h.citation for h in zero] == ["Pasal 1", "Pasal 2", "Pasal 3"]
    with pytest.raises(ValueError, match="shorter"):
        retrieval.rrf([[a], [b]], k=2, weights=(1.0,))
    with pytest.raises(ValueError, match="shorter"):
        retrieval.rrf([[a], [b]], k=2, weights=())
    with pytest.raises(ValueError, match="longer"):
        retrieval.rrf([[a], [b]], k=2, weights=(1.0, 1.0, 1.0))


def q(gold: list[tuple[int, int | None]], lang: str = "id") -> evaluate.Question:
    return evaluate.Question(
        "x", lang, "?", "factual", tuple(evaluate.Gold(p, a) for p, a in gold), ""
    )


def hit(*pasals: int, ayat: int | None = None, words: int = 10) -> Hit:
    return Hit(f"Pasal {pasals[0]}", pasals, ayat, " ".join(["w"] * words), 0.0)


def test_metrics_by_hand() -> None:
    question = q([(5, None), (30, 1)])  # two gold articles
    hits = [hit(9), hit(30, ayat=1), hit(12), hit(5), hit(30, ayat=2)]
    s = evaluate.score(question, hits, clauses=True)
    assert (s["hit@1"], s["hit@3"]) == (0.0, 1.0)
    assert (s["recall@3"], s["recall@5"]) == (0.5, 1.0)
    assert s["mrr"] == 0.5
    # Pasal 30 first at rank 2, Pasal 5 at rank 4; the second Pasal 30 clause earns nothing.
    dcg = 1 / math.log2(3) + 1 / math.log2(5)
    ideal = 1 + 1 / math.log2(3)
    assert s["ndcg@10"] == pytest.approx(dcg / ideal)
    assert s["context_words@5"] == 50
    assert s["clause_hit@3"] == 1.0  # Pasal 30 ayat (1) at rank 2


def test_a_window_counts_for_every_article_it_holds() -> None:
    s = evaluate.score(q([(5, None)]), [hit(4, 5, 6)])
    assert (s["hit@1"], s["mrr"], s["ndcg@10"]) == (1.0, 1.0, 1.0)
    assert "clause_hit@3" not in s  # a window is never one clause


def test_nothing_found() -> None:
    s = evaluate.score(q([(5, None)]), [])
    assert s["mrr"] == s["ndcg@10"] == s["recall@10"] == 0.0


def write(tmp_path: Path, rows: str) -> Path:
    path = tmp_path / "g.yaml"
    path.write_text("questions:\n" + rows, encoding="utf-8")
    return path


def test_golden_loader_checks_against_the_law(tmp_path: Path, pasals: list[law.Pasal]) -> None:
    good = '  - {id: a, lang: en, question: "breach?", type: obligation, gold: [{pasal: 46, ayat: 1}], support: "paling lambat 3 x 24 (tiga kali dua puluh empat) jam"}\n'
    [question] = evaluate.load_questions(write(tmp_path, good), pasals)
    assert question.articles == {46}
    with pytest.raises(ValueError, match="no clause Pasal 46 ayat 9"):
        evaluate.load_questions(write(tmp_path, good.replace("ayat: 1", "ayat: 9")), pasals)
    with pytest.raises(ValueError, match="support quote isn't in Pasal 46"):
        evaluate.load_questions(write(tmp_path, good.replace("3 x 24", "7 x 24")), pasals)
    with pytest.raises(ValueError, match="a: no gold clause"):
        evaluate.load_questions(
            write(tmp_path, good.replace("[{pasal: 46, ayat: 1}]", "[]")), pasals
        )
    with pytest.raises(ValueError, match="duplicate question ids"):
        evaluate.load_questions(write(tmp_path, good + good), pasals)


@pytest.mark.postgres
def test_retriever_end_to_end(empty_db: str, pasals: list[law.Pasal]) -> None:
    e = embed.FakeEmbedder()
    chunks = chunking.chunk(pasals, "structural")
    store.init(empty_db)
    store.write(chunks, e.embed([c.text for c in chunks]), e.name, empty_db)
    r = retrieval.Retriever("structural", chunks, e, empty_db)
    query = (
        "pemberitahuan secara tertulis paling lambat 3 x 24 jam kegagalan Pelindungan Data Pribadi"
    )
    for name in retrieval.RETRIEVERS:
        hits = r.search(query, name, 5)
        assert hits[0].citation == "Pasal 46 ayat (1)", name
    r.bm25_weight = 0.0  # the hybrid ranks as dense
    assert r.search(query, "hybrid", 10) == [
        store.Hit(h.citation, h.pasals, h.ayat, h.text, 1 / (retrieval.RRF_K + i))
        for i, h in enumerate(r.search(query, "dense", 10), start=1)
    ]
    with pytest.raises(ValueError, match="unknown retriever"):
        r.search(query, "magic", 5)


def test_the_golden_set_is_valid(pasals: list[law.Pasal]) -> None:
    questions = evaluate.load_questions(Path("data/golden/questions.yaml"), pasals)
    assert len(questions) == 60
    assert sum(q.lang == "id" for q in questions) == sum(q.lang == "en" for q in questions) == 30
    assert len({a for q in questions for a in q.articles}) >= 50
    assert {q.difficulty for q in questions} == {"easy", "paraphrased", "multi", "negative"}
    for q in questions:  # the question never names its article
        assert not any(f"pasal {a}" in q.question.lower() for a in q.articles), q.id


def test_ndcg_against_the_best_ranking_the_chunks_allow() -> None:
    question = q([(5, None), (6, None)])
    pool = [chunk(0, "x", (5, 6)), chunk(1, "y", (9,)), chunk(2, "z", (5,))]
    # A window holding both gold articles at rank 1 is the best possible: 1.0, not more.
    assert evaluate.score(question, [hit(5, 6), hit(9)], pool=pool)["ndcg@10"] == 1.0
    # The same window at rank 2: 2 / log2(3) against an ideal of 2 / log2(2).
    late = evaluate.score(question, [hit(9), hit(5, 6)], pool=pool)["ndcg@10"]
    assert late == pytest.approx((2 / math.log2(3)) / 2)
    # Without a pool the ideal is one article per rank, as for clause chunks.
    assert evaluate.score(question, [hit(9), hit(5), hit(6)])["ndcg@10"] == pytest.approx(
        (1 / math.log2(3) + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    )


def test_chance_hit_by_hand() -> None:
    chunks = [chunk(i, "x", (i,)) for i in range(1, 11)]  # ten one-article chunks
    question = q([(3, None)])
    assert evaluate.chance_hit(question, chunks, 1) == pytest.approx(0.1)
    assert evaluate.chance_hit(question, chunks, 3) == pytest.approx(
        1 - math.comb(9, 3) / math.comb(10, 3)
    )
    assert evaluate.chance_hit(question, chunks, 20) == 1.0
    windows = [chunk(0, "x", (1, 2, 3)), chunk(1, "y", (4, 5)), chunk(2, "z", (6,))]
    assert evaluate.chance_hit(question, windows, 1) == pytest.approx(1 / 3)
    assert evaluate.chance_hit(q([(99, None)]), windows, 3) == 0.0  # no relevant chunk


def test_the_loader_rejects_unknown_labels(tmp_path: Path, pasals: list[law.Pasal]) -> None:
    row = '  - {id: a, lang: en, question: "breach?", type: obligaton, gold: [{pasal: 46, ayat: 1}], support: "paling lambat 3 x 24"}\n'
    with pytest.raises(ValueError, match="a: type 'obligaton' not in"):
        evaluate.load_questions(write(tmp_path, row), pasals)
