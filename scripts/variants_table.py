"""What's next, item 1: two changes to the default setup, each measured on its own against
it, by a rule committed before either variant's scores were printed.

    bash scripts/variants.sh compare neighbours    # the two runs, into docs/results/variants/
    uv run python scripts/variants_table.py        # the table and the verdicts

The variants (`pdp-rag generate` flags; everything else as the baseline):
- compare: `--compare`, the system prompt also asks the model to compare the excerpts and
  pick the one that answers the question before citing it (the README's id-17 and id-19:
  a real clause cited for the wrong point).
- neighbours: `--neighbours`, each retrieved clause is shown with the rest of its article.

The rule:
1. The baseline is docs/results/generation-s22/structural-dense.json: clause chunks, dense
   retrieval, no reranker, qwen2.5:7b-8k answering and qwen2.5:14b-8k judging at an
   8,192-token context (44 of the 60 golden questions with a valid gold citation, 10 of
   10 unanswerable refused). Both models are unloaded before each variant's run.
2. The measure is valid gold citation (`generate.valid_gold_citation`) on the 60 golden
   questions, compared with the baseline question by question by the exact two-sided
   McNemar test (`generation_table.mcnemar`).
3. A variant is "better" only if p < 0.05 with more questions right only in the variant
   than only in the baseline, AND it still refuses at least 9 of the 10 unanswerable
   questions AND its answers average at least 4.5 on the judge's faithfulness. It is
   "worse" if p < 0.05 the other way. Anything else is "no detectable difference"; a
   variant below either floor is reported as failing it, whatever the test says.
4. Each variant is tested on its own against the baseline: two tests, each at 0.05, no
   correction for the pair.
5. The result is reported whatever it shows. id-17 and id-19 are read by hand.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from pdp_rag_eval import chunking, generate, law

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generation_table import mcnemar

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "docs/results/generation-s22/structural-dense.json"
OUT = ROOT / "docs/results/variants"
VARIANTS = ("compare", "neighbours")


def verdict(x: int, y: int, p: float, refused: int, faithfulness: float | None) -> str:
    """Rule 3: x questions right only in the variant, y only in the baseline."""
    floors = []
    if refused < 9:
        floors.append(f"refuses {refused} of 10 unanswerable (floor 9)")
    if (faithfulness or 0) < 4.5:
        floors.append(f"faithfulness {faithfulness} (floor 4.5)")
    if floors:
        return "fails a floor: " + "; ".join(floors)
    if p < 0.05:
        return "better" if x > y else "worse"
    return "no detectable difference"


def cell(report: dict[str, Any], words: dict[str, int]) -> dict[str, Any]:
    rows = report["questions"]
    golden = sorted(i for i in rows if rows[i]["answerable"])
    contexts = [rows[i]["context"] for i in rows]
    s = report["summary"]["answerable"]
    return {
        "valid_gold_citation": sum(generate.valid_gold_citation(rows[i]) for i in golden),
        "of": len(golden),
        "unanswerable_refused": sum(
            bool(r.get("refused")) for r in rows.values() if not r["answerable"]
        ),
        "golden_refused": sum(bool(rows[i].get("refused")) for i in golden),
        "faithfulness": s["faithfulness"],
        "helpfulness": s["helpfulness"],
        "citation_precision": s["citation_precision"],
        "clauses_shown": round(sum(map(len, contexts)) / len(contexts), 1),
        "words_shown": round(sum(words[c] for ctx in contexts for c in ctx) / len(contexts)),
        "max_tokens": report["max_tokens_used"],
        "_right": [generate.valid_gold_citation(rows[i]) for i in golden],
        "_ids": golden,
    }


def main() -> None:
    clauses = chunking.structural(law.load(ROOT / "data/uu-27-2022.txt"))
    # the words the model sees per clause: its text without the header line
    words = {generate.label(c): len(c.text.split("\n", 1)[1].split()) for c in clauses}
    base = cell(json.loads(BASELINE.read_text(encoding="utf-8")), words)
    cells = {"baseline": base}
    for name in VARIANTS:
        path = OUT / f"{name}.json"
        if path.exists():
            cells[name] = cell(json.loads(path.read_text(encoding="utf-8")), words)

    print(
        "| Setup | Valid gold citation | Only this / only baseline | p | Refused (golden) "
        "| Refused (unanswerable) | Faithfulness | Helpfulness | Words shown | Verdict |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|")
    summary: dict[str, object] = {"rule": __doc__.split("The rule:", 1)[1].strip()}
    for name, c in cells.items():
        assert c["_ids"] == base["_ids"], f"{name}: not the same golden questions"
        out = {k: v for k, v in c.items() if not k.startswith("_")}
        pair = list(zip(c["_ids"], c["_right"], base["_right"], strict=True))
        x, y, p = mcnemar(c["_right"], base["_right"])
        v = "-"
        if name != "baseline":
            v = verdict(x, y, p, c["unanswerable_refused"], c["faithfulness"])
            out["mcnemar"] = {"only_variant": x, "only_baseline": y, "p": p}
            out["right_only_in_variant"] = [i for i, a, b in pair if a and not b]
            out["right_only_in_baseline"] = [i for i, a, b in pair if b and not a]
            out["verdict"] = v
        test = "- | -" if name == "baseline" else f"{x} / {y} | {p:.3f}"
        print(
            f"| {name} | {c['valid_gold_citation']}/{c['of']} | {test} | {c['golden_refused']} "
            f"| {c['unanswerable_refused']}/10 | {c['faithfulness']} | {c['helpfulness']} "
            f"| {c['words_shown']} | {v} |"
        )
        summary[name] = out
    OUT.mkdir(parents=True, exist_ok=True)
    body = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (OUT / "summary.json").write_text(body, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
