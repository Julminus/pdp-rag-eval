"""S24i: every saved answer rescored with Pasal 1's definition numbers read as Pasal 1
(`generate.check(..., definitions=11)`), against the check as recorded. The rule and the
tests are in docs/prereg-s24i-definition-citations.md, committed (a8291d9) before any saved
answer was scored with it. No model runs; no existing results file changes.

    uv run python scripts/definition_citations.py   # -> docs/results/definition-citations.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generation_table import mcnemar

from pdp_rag_eval import evaluate, generate, law
from pdp_rag_eval.store import Hit

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "docs/results"
OUT = RESULTS / "definition-citations.json"
RECORDED = ("cited", "valid", "grounded", "gold_cited", "citation_precision")


def runs() -> list[Path]:
    """Every saved answer file: S21, the 18 S22 cells, S24b, S24d and the S24f held-out."""
    return [
        RESULTS / "generation-s21.json",
        *sorted((RESULTS / "generation-s22").glob("*-*.json")),
        *(RESULTS / "variants" / f"{n}.json" for n in ("compare", "neighbours")),
        *(RESULTS / "sentences" / f"{n}.json" for n in ("default", "sentences")),
        *(RESULTS / "heldout" / f"{n}.json" for n in ("default", "neighbours", "cited-sentences")),
    ]


def hit(label: str) -> Hit:
    """A saved context label back as a hit: `Pasal 20 ayat 2`, `Pasal 4-12` or `Pasal 7`."""
    m = re.fullmatch(r"Pasal (\d+)(?:-(\d+)| ayat (\d+))?", label)
    if m is None:
        raise ValueError(f"not a context label: {label!r}")
    first, last, ayat = m.groups()
    pasals = tuple(range(int(first), int(last or first) + 1))
    return Hit(label, pasals, int(ayat) if ayat else None, "", 0.0)


def rescore(
    path: Path, gold: dict[str, set[int]], index: dict[int, set[int | None]], n: int
) -> dict[str, Any]:
    rows = json.loads(path.read_text(encoding="utf-8"))["questions"]
    answerable = [i for i, r in rows.items() if r["answerable"]]
    before, after, changed, mismatch = {}, {}, [], []
    for i, r in rows.items():
        if r.get("answer") is None:
            before[i] = after[i] = r
            continue
        hits = [hit(c) for c in r["context"]]
        off = {**r, **generate.check(r["answer"], hits, index, gold.get(i))}
        on = {**r, **generate.check(r["answer"], hits, index, gold.get(i), n)}
        mismatch += [f"{i}.{k}" for k in RECORDED if k in r and off[k] != r[k]]
        before[i], after[i] = off, on
        if on["read_as_definition"]:
            read = on["read_as_definition"]
            changed.append(
                {
                    "id": i,
                    "read_as_definition": read,
                    "cited_before": off["cited"],
                    "cited_after": on["cited"],
                    # the guard: a changed citation that named a gold article before
                    "read_was_gold": bool(set(read) & gold.get(i, set())),
                    "valid_gold_citation": [
                        generate.valid_gold_citation(off),
                        generate.valid_gold_citation(on),
                    ],
                }
            )
    if mismatch:
        raise SystemExit(f"{path}: the check doesn't reproduce the recorded rows: {mismatch}")
    right_after = [generate.valid_gold_citation(after[i]) for i in answerable]
    right_before = [generate.valid_gold_citation(before[i]) for i in answerable]
    gained, lost, p = mcnemar(right_after, right_before)
    answered = [i for i, r in rows.items() if r.get("answer") is not None]
    return {
        "answerable": len(answerable),
        "valid_gold_citation": [sum(right_before), sum(right_after)],
        "mcnemar_valid_gold_citation": {"only_with": gained, "only_without": lost, "p": p},
        "grounded": [
            sum(bool(before[i]["grounded"]) for i in answered),
            sum(bool(after[i]["grounded"]) for i in answered),
        ],
        "answered": len(answered),
        "changed": changed,
    }


def main() -> None:
    pasals = law.load(ROOT / "data/uu-27-2022.txt")
    index, n = generate.clause_index(pasals), generate.definition_count(pasals)
    gold = {
        q.id: q.articles
        for name in ("questions", "heldout")
        for q in evaluate.load_questions(ROOT / f"data/golden/{name}.yaml", pasals)
    }
    out: dict[str, Any] = {
        "rule": "docs/prereg-s24i-definition-citations.md (a8291d9)",
        "definitions": n,
        "runs": {
            str(p.relative_to(RESULTS)).replace("\\", "/"): rescore(p, gold, index, n)
            for p in runs()
        },
    }
    changed = [c for r in out["runs"].values() for c in r["changed"]]
    out["totals"] = {
        "answers_changed": len(changed),
        "runs_with_a_change": sum(bool(r["changed"]) for r in out["runs"].values()),
        "gained": sum(c["valid_gold_citation"] == [False, True] for c in changed),
        "lost": sum(c["valid_gold_citation"] == [True, False] for c in changed),
        "read_was_gold": sum(c["read_was_gold"] for c in changed),
    }
    body = json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    OUT.write_text(body, encoding="utf-8", newline="\n")
    print("| run | valid gold citation (without, with) | gained-lost, p | grounded | changed |")
    print("|---|---|---|---|---|")
    for name, r in out["runs"].items():
        m = r["mcnemar_valid_gold_citation"]
        (b, a), (gb, ga) = r["valid_gold_citation"], r["grounded"]
        ids = ", ".join(c["id"] for c in r["changed"]) or "-"
        print(
            f"| {name} | {b} -> {a} of {r['answerable']} | {m['only_with']}-{m['only_without']}, "
            f"p = {m['p']:.3g} | {gb} -> {ga} of {r['answered']} | {ids} |"
        )
    print(out["totals"])


if __name__ == "__main__":
    main()
