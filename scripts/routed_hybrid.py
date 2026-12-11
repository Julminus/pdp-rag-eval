"""A language-routed hybrid, computed from the saved matrix: dense for English questions,
hybrid (dense + BM25 by reciprocal rank fusion) for Indonesian ones.

The law's text is Indonesian, so BM25's word matching can't help an English question; this is
the simplest form of "a hybrid that weighs BM25 by the question's language" (README, What's
next 2). It needs no new retrieval: per question, its hit@3 is the dense cell's (English) or
the hybrid cell's (Indonesian), so it is read from docs/results/matrix-s22.json. It uses each
question's labelled language (a deployed version would need a language detector). Written
after the matrix was seen, so it is reported as a post-hoc reading, not a pre-registered test.

    uv run python scripts/routed_hybrid.py --out docs/results/routed-hybrid.json
"""

from __future__ import annotations

import argparse
import json
from math import comb
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CHUNKINGS = ("structural", "fixed-256", "fixed-512")


def mcnemar(b: int, c: int) -> float:
    """Exact two-sided McNemar p on the discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2**n)


def routed(results: dict[str, Any], cell: str) -> dict[str, Any]:
    chunking, rerank = cell.split("+", 1) if "+" in cell else (cell, "")
    suffix = f"+{rerank}" if rerank else ""
    dense = results[f"{chunking}/dense{suffix}"]["questions"]
    hybrid = results[f"{chunking}/hybrid{suffix}"]["questions"]
    route = {q: (dense[q] if q.startswith("en-") else hybrid[q])["hit@3"] for q in dense}
    n = len(route)

    def versus(other: dict[str, Any]) -> dict[str, Any]:
        better = sum(route[q] > other[q]["hit@3"] for q in route)
        worse = sum(route[q] < other[q]["hit@3"] for q in route)
        return {
            "routed_better": better,
            "routed_worse": worse,
            "p": round(mcnemar(better, worse), 3),
        }

    return {
        "questions": n,
        "hit@3": {
            "routed": round(sum(route.values()) / n, 4),
            "dense": round(sum(v["hit@3"] for v in dense.values()) / n, 4),
            "hybrid": round(sum(v["hit@3"] for v in hybrid.values()) / n, 4),
        },
        "vs_dense": versus(dense),
        "vs_hybrid": versus(hybrid),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    results = json.loads((ROOT / "docs/results/matrix-s22.json").read_text(encoding="utf-8"))[
        "results"
    ]
    cells = [c + r for c in CHUNKINGS for r in ("", "+rerank")]
    out = {
        "source": "docs/results/matrix-s22.json",
        "metric": "hit@3",
        "cells": {c: routed(results, c) for c in cells},
    }
    args.out.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    for c, r in out["cells"].items():
        print(c, r["hit@3"], r["vs_dense"], r["vs_hybrid"])


# Self-check: the exact McNemar test on known counts.
assert mcnemar(0, 0) == 1.0
assert round(mcnemar(9, 1), 3) == 0.021  # 2 * 11/1024
assert mcnemar(3, 3) == 1.0

if __name__ == "__main__":
    main()
