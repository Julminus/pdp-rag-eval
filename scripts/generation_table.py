"""The S22 results table, and the winning configuration by a rule fixed before the answers
were read (committed while the generation matrix was still running).

    uv run python scripts/generation_table.py

Reads docs/results/matrix-s22.json (retrieval) and docs/results/generation-s22/*.json
(answers), prints a Markdown table and writes docs/results/generation-s22/summary.json.

The rule:
1. A cell qualifies if it refuses at least 9 of the 10 unanswerable questions and its
   answers average at least 4.5 on the judge's faithfulness.
2. The primary measure is `correct`: the share of the 60 golden questions answered (not
   refused) with citations that all exist in the law and include a gold article.
3. The winner is the qualifying cell with the highest `correct`, except that a cell whose
   difference from it is not significant (exact paired McNemar test on the same 60
   questions, p >= 0.05) and needs fewer context words wins instead: equal quality for
   less context is cheaper and faster.
"""

from __future__ import annotations

import json
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/results/generation-s22"


def correct(row: dict[str, object]) -> bool:
    return bool(
        row["answerable"]
        and row.get("answer") is not None
        and not row["refused"]
        and row["valid"]
        and row.get("gold_cited")
    )


def mcnemar(a: list[bool], b: list[bool]) -> tuple[int, int, float]:
    """Exact two-sided McNemar test: (only a right, only b right, p)."""
    x = sum(1 for i, j in zip(a, b, strict=True) if i and not j)
    y = sum(1 for i, j in zip(a, b, strict=True) if j and not i)
    n = x + y
    if n == 0:
        return x, y, 1.0
    p = 2 * sum(comb(n, i) for i in range(min(x, y) + 1)) / 2**n
    return x, y, min(p, 1.0)


def main() -> None:
    retrieval = json.loads((ROOT / "docs/results/matrix-s22.json").read_text(encoding="utf-8"))
    cells = {}
    for path in sorted(OUT.glob("*.json")):
        if path.name == "summary.json":
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        r = report["retrieval"]
        key = f"{r['strategy']}/{r['retriever']}" + ("+rerank" if r["reranker"] else "")
        rows = report["questions"]
        golden = [q for q in rows.values() if q["answerable"]]
        unanswerable = [q for q in rows.values() if not q["answerable"]]
        s = report["summary"]["answerable"]
        cells[key] = {
            "hit@3": retrieval["results"][key]["overall"]["hit@3"],
            "words@5": round(retrieval["results"][key]["overall"]["context_words@5"]),
            "correct": round(sum(map(correct, golden)) / len(golden), 3),
            "refused": s["refused"],
            "unanswerable_refused": sum(bool(q.get("refused")) for q in unanswerable),
            "gold_cited": s["gold_cited"],
            "valid": s["valid"],
            "faithfulness": s["faithfulness"],
            "helpfulness": s["helpfulness"],
            "max_tokens": report["max_tokens_used"],
            "_correct": [
                correct(rows[i]) for i in sorted(i for i in rows if rows[i]["answerable"])
            ],
        }

    qualified = {
        k: c
        for k, c in cells.items()
        if c["unanswerable_refused"] >= 9 and (c["faithfulness"] or 0) >= 4.5
    }
    if not qualified:
        raise SystemExit(f"no cell qualifies (of {len(cells)} with answers)")
    best = max(qualified, key=lambda k: (qualified[k]["correct"], -qualified[k]["words@5"]))
    winner, reason = best, "the highest share correct"
    for k in sorted(qualified, key=lambda k: qualified[k]["words@5"]):
        if qualified[k]["words@5"] >= qualified[best]["words@5"]:
            break
        x, y, p = mcnemar(qualified[best]["_correct"], qualified[k]["_correct"])
        if p >= 0.05:
            winner = k
            reason = (
                f"not significantly worse than {best} ({x} vs {y} discordant questions, "
                f"p = {p:.2f}) with fewer context words"
            )
            break

    print("| Cell | hit@3 | words | correct | refused (golden) | refused (unanswerable) | "
          "gold cited | valid | faithfulness | helpfulness |")  # fmt: skip
    print("|---|---|---|---|---|---|---|---|---|---|")
    for k, c in cells.items():
        mark = "**" if k == winner else ""
        print(
            f"| {mark}{k}{mark} | {c['hit@3']:.2f} | {c['words@5']:,} | {c['correct']:.2f} | "
            f"{c['refused']:.2f} | {c['unanswerable_refused']}/10 | {c['gold_cited']:.2f} | "
            f"{c['valid']:.2f} | {c['faithfulness']:.2f} | {c['helpfulness']:.2f} |"
        )
    print(f"\nwinner: {winner}: {reason}")
    summary = {
        "rule": __doc__.split("The rule:", 1)[1].strip(),
        "winner": winner,
        "reason": reason,
        "best_by_correct": best,
        "cells": {
            k: {n: v for n, v in c.items() if not n.startswith("_")} for k, c in cells.items()
        },
    }
    body = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (OUT / "summary.json").write_text(body, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
