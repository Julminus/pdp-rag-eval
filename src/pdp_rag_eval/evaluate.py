"""The golden set and the retrieval metrics.

Relevance is at the article level: a retrieved chunk is relevant if it contains a gold
article (Pasal). That lets one scale compare clause chunks with 512-word windows, but it
flatters windows, which contain several articles each, so every result also reports how
many words of context the top 5 chunks cost. For clause chunks the clause-level hit rate
(the exact gold ayat) is reported too.

- hit@k: some gold article is in the top k
- recall@k: the share of the question's gold articles covered by the top k
- MRR: 1 / the rank of the first relevant chunk (0 if none in the top 10)
- nDCG@10: each gold article earns credit once, at the first rank that covers it (the
  "novelty" form of nDCG), against the best ranking the chunks allow: a clause retriever
  isn't asked to also return every other clause of a gold article, and a window holding
  two gold articles is measured against windows, not against one article per rank
- hit@k by chance: what a random ranking of the same chunks would score, the floor that
  big windows start from (a top 3 of 11 windows is a quarter of the law)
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


LANGS = {"id", "en"}
TYPES = {
    "factual",
    "definition",
    "right",
    "obligation",
    "sanction",
    "procedure",
    "multi-article",
    "negative",
}
DIFFICULTIES = {"", "easy", "paraphrased", "multi", "negative"}


def load_questions(path: Path, pasals: Sequence[Pasal]) -> list[Question]:
    """Read the golden set and check it against the law: every gold clause exists, and each
    question's `support` quote is in its first gold clause, word for word."""
    data: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    by_number = {p.number: p for p in pasals}
    out = []
    for row in data["questions"]:
        for field, allowed in (("lang", LANGS), ("type", TYPES), ("difficulty", DIFFICULTIES)):
            if row.get(field, "") not in allowed:
                raise ValueError(
                    f"{row['id']}: {field} {row.get(field)!r} not in {sorted(allowed)}"
                )
        gold = tuple(Gold(int(g["pasal"]), g.get("ayat")) for g in row.get("gold") or ())
        if not gold:
            raise ValueError(f"{row['id']}: no gold clause")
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
    q: Question, hits: Sequence[Hit], clauses: bool = False, pool: Sequence[Chunk] = ()
) -> dict[str, float]:
    """The metrics for one question. `clauses`: the hits are clause chunks, so the
    clause-level hit rate means something (a window is never one clause). `pool`: all the
    chunks they came from, for nDCG's ideal ranking (without it: one article per rank)."""
    rel = [relevant(h, q) for h in hits[:10]]
    out: dict[str, float] = {}
    for k in KS:
        top = hits[:k]
        covered = {n for h in top for n in h.pasals} & q.articles
        out[f"hit@{k}"] = float(any(rel[:k]))
        out[f"recall@{k}"] = len(covered) / len(q.articles)
    first = next((i for i, r in enumerate(rel, start=1) if r), None)
    out["mrr"] = 1 / first if first else 0.0
    seen: set[int] = set()
    dcg = 0.0
    for i, h in enumerate(hits[:10]):
        new = (set(h.pasals) & q.articles) - seen
        seen |= new
        dcg += len(new) / math.log2(i + 2)
    ideal = _ideal_dcg(q.articles, pool)
    out["ndcg@10"] = dcg / ideal if ideal else 0.0
    out["context_words@5"] = float(sum(len(h.text.split()) for h in hits[:5]))
    if clauses:
        gold = {(g.pasal, g.ayat) for g in q.gold}
        out["clause_hit@3"] = float(any((h.pasals[0], h.ayat) in gold for h in hits[:3]))
    return out


def _ideal_dcg(gold: set[int], pool: Sequence[Chunk]) -> float:
    """The DCG of a greedy top 10: at each rank, the chunk that covers the most gold articles
    not covered yet. Greedy is not always the best ranking: with overlapping windows a tie
    at rank 1 can cost more later (gold 1-8, windows 3-6, 1-4 and 5-8: 3-6 first scores
    less than 1-4 then 5-8), so the ideal can come out low and nDCG above 1. On this law's
    three chunkings and 100 questions greedy equals the exhaustive ideal (checked 2026-12-15)."""
    if not pool:
        return sum(1 / math.log2(i + 2) for i in range(min(len(gold), 10)))
    left, dcg = set(gold), 0.0
    for i in range(10):
        best = max((len(set(c.pasals) & left) for c in pool), default=0)
        if best == 0:
            break
        dcg += best / math.log2(i + 2)
        chosen = next(c for c in pool if len(set(c.pasals) & left) == best)
        left -= set(chosen.pasals)
    return dcg


def chance_hit(q: Question, chunks: Sequence[Chunk], k: int) -> float:
    """P(some relevant chunk is in the top k) for a random ranking of the chunks."""
    n = len(chunks)
    misses = n - sum(1 for c in chunks if set(c.pasals) & q.articles)
    return 1 - math.comb(misses, min(k, n)) / math.comb(n, min(k, n))


def summarize(rows: Sequence[dict[str, float]]) -> dict[str, float]:
    keys = rows[0].keys() if rows else []
    return {k: round(mean(r[k] for r in rows), 4) for k in keys}
