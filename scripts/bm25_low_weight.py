"""S24m: BM25 weights below 0.25 on clause chunks, and every weight on 512-word windows,
chosen on the 60 golden questions and tested on the 40 held-out ones, as S24h
(scripts/bm25_weight.py) did. Retrieval only: no generator, no judge. The rule is
docs/prereg-s24m-bm25-low-weight.md, pushed before any of these runs.

    W="0 0.02 0.05 0.1 0.15 0.2 0.25 0.5 0.75 1"; D=docs/results/bm25-low-weight
    RUN="uv run --extra rerank pdp-rag evaluate --strategies structural fixed-512
         --retrievers dense hybrid --rerank BAAI/bge-reranker-v2-m3"
    for w in $W; do $RUN --bm25-weight $w --out $D/questions-w$w.json; done
    uv run python scripts/bm25_low_weight.py select     # the choice, committed before the 40
    for w in $W; do $RUN --bm25-weight $w --golden data/golden/heldout.yaml \\
        --cache data/cache/s24f --out $D/heldout-w$w.json; done
    uv run python scripts/bm25_low_weight.py confirm    # the tests
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from bm25_weight import Rows, cell, choose, compare, describe, lang

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/results/bm25-low-weight"
S24H = ROOT / "docs/results/bm25-weight"
GRID = (0.0, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.5, 0.75, 1.0)
STRATEGIES = ("structural", "fixed-512")
SETTINGS = ("", "+rerank")
ALPHA = 0.05 / 8  # four cells, primary and Indonesian


def runs(prefix: str, strategy: str, setting: str) -> tuple[dict[float, Rows], dict[float, Rows]]:
    """Each run's dense cell, and its hybrid, by weight."""
    files = {w: OUT / f"{prefix}-w{w:g}.json" for w in GRID}
    return (
        {w: cell(f, "dense", setting, strategy) for w, f in files.items()},
        {w: cell(f, "hybrid", setting, strategy) for w, f in files.items()},
    )


def differ(ours: Rows, theirs: Rows, label: str) -> list[str]:
    """Questions whose top 5 or hit@3 aren't the saved ones."""
    if set(ours) != set(theirs):
        return [f"{label}: different questions"]
    return [
        f"{label} {q}: {ours[q]['top5']} != {row['top5']}"
        for q, row in sorted(theirs.items())
        if (ours[q]["top5"], ours[q]["hit@3"]) != (row["top5"], row["hit@3"])
    ]


def check(
    strategy: str, setting: str, dense: dict[float, Rows], hybrid: dict[float, Rows]
) -> list[str]:
    """Rule step 1: the saved matrix's cells, and S24h's clause hybrids, reproduced."""
    matrix = ROOT / "docs/results/matrix-s22.json"
    saved_dense = cell(matrix, "dense", setting, strategy)
    name = f"{strategy}{setting}"
    problems = [p for w in GRID for p in differ(dense[w], saved_dense, f"{name} dense w{w:g}")]
    problems += differ(hybrid[0.0], saved_dense, f"{name} hybrid w0 vs dense")
    if strategy == "fixed-512":
        problems += differ(hybrid[1.0], cell(matrix, "hybrid", setting, strategy), f"{name} w1")
    else:
        for w in (0.25, 0.5, 0.75, 1.0):
            s24h = cell(S24H / f"questions-w{w:g}.json", "hybrid", setting)
            problems += differ(hybrid[w], s24h, f"{name} hybrid w{w:g} vs S24h")
    return problems


def hits(rows: Rows, ids: list[str]) -> int:
    return int(sum(rows[q]["hit@3"] for q in ids))


def select() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for strategy in STRATEGIES:
        for setting in SETTINGS:
            dense, hybrid = runs("questions", strategy, setting)
            problems = check(strategy, setting, dense, hybrid)
            if problems:
                raise SystemExit("step 1 failed:\n" + "\n".join(problems))
            ids = sorted(dense[0.0])
            ind = [q for q in ids if lang(q) == "id"]
            out[strategy + setting] = {
                "weight": choose(hybrid, ids),
                "weight_id": choose(hybrid, ind),
                "hit@3_by_weight": {
                    f"{w:g}": {
                        "all": hits(hybrid[w], ids),
                        **{
                            c: hits(hybrid[w], [q for q in ids if lang(q) == c])
                            for c in ("en", "id")
                        },
                    }
                    for w in GRID
                },
                "questions": len(ids),
                "dense": describe(dense[0.0]),
            }
    return out


def confirm(selection: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for strategy in STRATEGIES:
        for setting in SETTINGS:
            chosen = selection[strategy + setting]
            dense_by_run, hybrid = runs("heldout", strategy, setting)
            dense = dense_by_run[0.0]
            # dense doesn't depend on the weight; a run that differs would mean a broken run
            assert all(d == dense for d in dense_by_run.values()), strategy + setting
            assert hybrid[0.0] == dense, strategy + setting  # w = 0 ranks as dense
            ids = sorted(dense)
            tests: dict[str, Any] = {}
            for name, w, subset in (
                ("primary", chosen["weight"], ids),
                ("indonesian", chosen["weight_id"], [q for q in ids if lang(q) == "id"]),
            ):
                # a weight of 0 ranks exactly as dense: "the 60 chose dense" is the result
                vs = (
                    None
                    if w == 0
                    else compare(*({q: r[q] for q in subset} for r in (hybrid[w], dense)))
                )
                tests[name] = {
                    "weight": w,
                    "questions": len(subset),
                    "hit@3": hits(hybrid[w], subset),
                    "dense_hit@3": hits(dense, subset),
                    "vs_dense": vs,
                    "justifies_answer_test": bool(
                        vs and vs["only_this"] > vs["only_other"] and vs["p"] < ALPHA
                    ),
                }
            out[strategy + setting] = {
                "tests": tests,
                "dense": describe(dense),
                "chosen": describe(hybrid[chosen["weight"]]),
                "exploratory_by_weight": {f"{w:g}": describe(hybrid[w]) for w in GRID},
                "exploratory_40_would_choose": choose(hybrid, ids),
            }
    passed = any(t["justifies_answer_test"] for s in out.values() for t in s["tests"].values())
    out["alpha"] = ALPHA
    out["decision"] = "answer-level test justified" if passed else "no answer-level test"
    return out


def main(stage: str) -> None:
    if stage == "select":
        result = select()
        path = OUT / "selection.json"
    elif stage == "confirm":
        result = confirm(json.loads((OUT / "selection.json").read_text(encoding="utf-8")))
        path = OUT / "summary.json"
    else:
        raise SystemExit("usage: bm25_low_weight.py select|confirm")
    path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
