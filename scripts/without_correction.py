"""What one text correction does to retrieval: the matrix re-run without it, against the
recorded matrix (which has every correction).

Ingests the law without that correction, runs the matrix (`pdp-rag evaluate --rerank`),
ingests the corrected law back (in `finally`), and writes, per cell, how many of the 60
questions hit at each k with and without it, and which questions moved. Needs `make db`,
Ollama with bge-m3 and the rerank extra (`uv sync --extra rerank`).

    uv run python scripts/without_correction.py 20
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from pdp_rag_eval import cli, law

ROOT = Path(__file__).resolve().parents[1]
RECORDED = ROOT / "docs/results/matrix-s22.json"
KS = ("hit@1", "hit@3", "hit@5", "hit@10")


def compare(recorded: dict[str, Any], without: dict[str, Any]) -> dict[str, Any]:
    for key in ("golden", "questions", "embedder", "reranker"):
        if recorded[key] != without[key]:
            raise SystemExit(f"{key} differs: {recorded[key]!r} vs {without[key]!r}")
    cells = {}
    for cell, rec in recorded["results"].items():
        new = without["results"][cell]["questions"]
        qs = rec["questions"]
        moved = {
            q: {
                **{k: [row[k], new[q][k]] for k in KS if row[k] != new[q][k]},
                "top5": [row["top5"], new[q]["top5"]],
            }
            for q, row in qs.items()
            if any(row[k] != new[q][k] for k in KS)
        }
        cells[cell] = {
            "with": {k: round(sum(r[k] for r in qs.values())) for k in KS},
            "without": {k: round(sum(r[k] for r in new.values())) for k in KS},
            "top5_changed": sum(qs[q]["top5"] != new[q]["top5"] for q in qs),
            "moved": moved,
        }
    return cells


def run(argv: list[str]) -> None:
    if cli.main(argv) != 0:
        raise SystemExit(f"pdp-rag {argv[0]} failed")


def main(pasal: int) -> None:
    real = law.corrections
    kept = [f for f in real() if f["pasal"] != pasal]
    if len(kept) != len(real()) - 1:
        raise SystemExit(f"no single correction for Pasal {pasal}")
    out = Path(tempfile.mkdtemp()) / "matrix.json"
    law.corrections = lambda: kept
    try:
        run(["ingest"])
        run(["evaluate", "--rerank", "BAAI/bge-reranker-v2-m3", "--out", str(out)])
    finally:
        law.corrections = real
        if cli.main(["ingest"]) != 0:  # the real index back
            print("error: the index was NOT restored; run `pdp-rag ingest`", file=sys.stderr)
    result = {
        "what": f"the retrieval matrix without the Pasal {pasal} correction, against "
        f"{RECORDED.relative_to(ROOT).as_posix()} (all corrections); counts of 60 questions; "
        "moved: [with, without], top5 included",
        "cells": compare(
            json.loads(RECORDED.read_text(encoding="utf-8")),
            json.loads(out.read_text(encoding="utf-8")),
        ),
    }
    path = ROOT / f"docs/results/without-p{pasal}.json"
    path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main(int(sys.argv[1]))
