"""The golden set and the retrieval metrics.

Relevance is at the article level: a retrieved chunk is relevant if it contains a gold
article (Pasal). That lets one scale compare clause chunks with 512-word windows, but it
flatters windows, which contain several articles each, so every result also reports how
many words of context the top 5 chunks cost. For clause chunks the clause-level hit rate
(the exact gold ayat) is reported too.

- hit@k: some gold article is in the top k
- recall@k: the share of the question's gold articles covered by the top k
- MRR: 1 / the rank of the first relevant chunk (0 if none in the top 10)
- nDCG@10: binary relevance by rank, against the best ranking the index allows
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any

import yaml

from pdp_rag_eval.chunking import Chunk
from pdp_rag_eval.law import Pasal
from pdp_rag_eval.store import Hit

KS = (1, 3, 5, 10)


@dataclass(frozen=True)
class Gold:
    pasal: int
    ayat: int | None


@dataclass(frozen=True)
class Question:
    id: str
    lang: str
    question: str
    type: str
    gold: tuple[Gold, ...]
    support: str
    difficulty: str = ""  # easy | paraphrased | multi | negative, when the set says

    @property
    def articles(self) -> set[int]:
        return {g.pasal for g in self.gold}


def load_questions(path: Path, pasals: Sequence[Pasal]) -> list[Question]:
    """Read the golden set and check it against the law: every gold clause exists, and each
    question's `support` quote is in its first gold clause, word for word."""
    data: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    by_number = {p.number: p for p in pasals}
    out = []
    for row in data["questions"]:
        gold = tuple(Gold(int(g["pasal"]), g.get("ayat")) for g in row["gold"])
        for g in gold:
            p = by_number.get(g.pasal)
            if p is None or g.ayat not in {a.number for a in p.ayat}:
                raise ValueError(f"{row['id']}: no clause Pasal {g.pasal} ayat {g.ayat}")
        first = gold[0]
        text = " ".join(a.text for a in by_number[first.pasal].ayat if a.number == first.ayat)
        if " ".join(row["support"].split()) not in " ".join(text.split()):
            raise ValueError(f"{row['id']}: its support quote isn't in Pasal {first.pasal}")
        out.append(
            Question(
                row["id"],
                row["lang"],
                row["question"],
                row["type"],
                gold,
                row["support"],
                row.get("difficulty", ""),
            )
        )
    ids = [q.id for q in out]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate question ids")
    return out


def relevant(hit: Hit, q: Question) -> bool:
    return bool(set(hit.pasals) & q.articles)


def score(
    q: Question, hits: Sequence[Hit], relevant_in_index: int, clauses: bool = False
) -> dict[str, float]:
    """The metrics for one question. `clauses`: the hits are clause chunks, so the
    clause-level hit rate means something (a window is never one clause)."""
    rel = [relevant(h, q) for h in hits[:10]]
    out: dict[str, float] = {}
    for k in KS:
        top = hits[:k]
        covered = {n for h in top for n in h.pasals} & q.articles
        out[f"hit@{k}"] = float(any(rel[:k]))
        out[f"recall@{k}"] = len(covered) / len(q.articles)
    first = next((i for i, r in enumerate(rel, start=1) if r), None)
    out["mrr"] = 1 / first if first else 0.0
    dcg = sum(1 / math.log2(i + 2) for i, r in enumerate(rel) if r)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(relevant_in_index, 10)))
    out["ndcg@10"] = dcg / ideal if ideal else 0.0
    out["context_words@5"] = float(sum(len(h.text.split()) for h in hits[:5]))
    if clauses:
        gold = {(g.pasal, g.ayat) for g in q.gold}
        out["clause_hit@3"] = float(any((h.pasals[0], h.ayat) in gold for h in hits[:3]))
    return out


def relevant_chunks(q: Question, chunks: Sequence[Chunk]) -> int:
    return sum(1 for c in chunks if set(c.pasals) & q.articles)


def summarize(rows: Sequence[dict[str, float]]) -> dict[str, float]:
    keys = rows[0].keys() if rows else []
    return {k: round(mean(r[k] for r in rows), 4) for k in keys}
