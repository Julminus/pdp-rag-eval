"""S24j: every saved answer rescored with `[Pasal 1 ayat N]` read as Pasal 1 when definition
N was shown (`generate.check(..., definition_starts=...)`), against the check as recorded;
and, secondary, with S24i's rule too. The rule and the tests are in
docs/prereg-s24j-definition-clauses.md, committed (93078b1) before any saved answer was
scored with it. No model runs; no existing results file changes.

    uv run python scripts/definition_clauses.py   # -> docs/results/definition-clauses.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from definition_citations import RECORDED, RESULTS, ROOT, runs
from generation_table import mcnemar

from pdp_rag_eval import chunking, evaluate, generate, law
from pdp_rag_eval.law import Pasal
from pdp_rag_eval.store import Hit

OUT = RESULTS / "definition-clauses.json"


def chunks_by_label(pasals: list[Pasal], strategy: str) -> dict[str, Hit]:
    """Each context label as the chunk the model was shown; a label must name one chunk."""
    out: dict[str, Hit] = {}
    for c in chunking.chunk(pasals, strategy):
        lab = generate.label(Hit(c.citation, c.pasals, c.ayat, c.text, 0.0))
        if lab in out:
            raise SystemExit(f"{strategy}: two chunks labelled {lab!r}")
        out[lab] = Hit(c.citation, c.pasals, c.ayat, c.text, 0.0)
    return out


def rescore(
    path: Path,
    gold: dict[str, set[int]],
    index: dict[int, set[int | None]],
    pasals: list[Pasal],
    n: int,
    starts: list[str],
) -> dict[str, Any]:
    saved = json.loads(path.read_text(encoding="utf-8"))
    shown = chunks_by_label(pasals, saved["retrieval"]["strategy"])
    rows = saved["questions"]
    answerable = [i for i, r in rows.items() if r["answerable"]]
    off, on, both, changed, mismatch = {}, {}, {}, [], []
    for i, r in rows.items():
        if r.get("answer") is None:
            off[i] = on[i] = both[i] = r
            continue
        hits = [shown[c] for c in r["context"]]
        g = gold.get(i)
        off[i] = {**r, **generate.check(r["answer"], hits, index, g)}
        on[i] = {**r, **generate.check(r["answer"], hits, index, g, 0, starts)}
        both[i] = {**r, **generate.check(r["answer"], hits, index, g, n, starts)}
        mismatch += [f"{i}.{k}" for k in RECORDED if k in r and off[i][k] != r[k]]
        if on[i]["read_clause_as_definition"]:
            changed.append(
                {
                    "id": i,
                    "read_clause_as_definition": on[i]["read_clause_as_definition"],
                    "cited_before": off[i]["cited"],
                    "cited_after": on[i]["cited"],
                    "valid_gold_citation": [
                        generate.valid_gold_citation(off[i]),
                        generate.valid_gold_citation(on[i]),
                    ],
                }
            )
    if mismatch:
        raise SystemExit(f"{path}: the check doesn't reproduce the recorded rows: {mismatch}")

    def right(rs: dict[str, Any]) -> list[bool]:
        return [generate.valid_gold_citation(rs[i]) for i in answerable]

    gained, lost, p = mcnemar(right(on), right(off))
    g2, l2, p2 = mcnemar(right(both), right(off))
    return {
        "answerable": len(answerable),
        "valid_gold_citation": [sum(right(off)), sum(right(on))],
        "mcnemar_valid_gold_citation": {"only_with": gained, "only_without": lost, "p": p},
        "with_s24i_too": {
            "valid_gold_citation": sum(right(both)),
            "mcnemar": {"only_with": g2, "only_without": l2, "p": p2},
        },
        "changed": changed,
        "_right": {"recorded": right(off), "s24j": right(on), "both": right(both)},
    }


def main() -> None:
    pasals = law.load(ROOT / "data/uu-27-2022.txt")
    index = generate.clause_index(pasals)
    n, starts = generate.definition_count(pasals), generate.definition_starts(pasals)
    gold = {
        q.id: q.articles
        for name in ("questions", "heldout")
        for q in evaluate.load_questions(ROOT / f"data/golden/{name}.yaml", pasals)
    }
    scored = {
        str(p.relative_to(RESULTS)).replace("\\", "/"): rescore(p, gold, index, pasals, n, starts)
        for p in runs()
    }
    out: dict[str, Any] = {
        "rule": "docs/prereg-s24j-definition-clauses.md (93078b1)",
        "definition_starts": starts,
        "runs": {k: {x: y for x, y in r.items() if x != "_right"} for k, r in scored.items()},
    }
    changed = [c for r in out["runs"].values() for c in r["changed"]]
    out["totals"] = {
        "answers_changed": len(changed),
        "runs_with_a_change": sum(bool(r["changed"]) for r in out["runs"].values()),
        "gained": sum(c["valid_gold_citation"] == [False, True] for c in changed),
        "lost": sum(c["valid_gold_citation"] == [True, False] for c in changed),
        "unchanged_still_not_right": sum(
            c["valid_gold_citation"] == [False, False] for c in changed
        ),
    }
    # exploratory: the README's S22 comparisons (the pick and plain clause/dense against
    # each other cell), as recorded, with this rule, and with both rules
    s22 = {k.split("/")[1][:-5]: r["_right"] for k, r in scored.items() if "generation-s22/" in k}
    out["s22_comparisons"] = {
        f"{a} vs {b}": {m: mcnemar(s22[a][m], s22[b][m]) for m in ("recorded", "s24j", "both")}
        for a in ("structural-dense-rerank", "structural-dense")
        for b in s22
        if b != a
    }
    body = json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    OUT.write_text(body, encoding="utf-8", newline="\n")
    print("| run | valid gold citation (recorded, S24j, both) | S24j gained-lost, p | changed |")
    print("|---|---|---|---|")
    for name, r in out["runs"].items():
        m = r["mcnemar_valid_gold_citation"]
        (b, a), w = r["valid_gold_citation"], r["with_s24i_too"]["valid_gold_citation"]
        ids = ", ".join(c["id"] for c in r["changed"]) or "-"
        print(
            f"| {name} | {b} / {a} / {w} of {r['answerable']} | {m['only_with']}-"
            f"{m['only_without']}, p = {m['p']:.3g} | {ids} |"
        )
    print(out["totals"])


if __name__ == "__main__":
    main()
