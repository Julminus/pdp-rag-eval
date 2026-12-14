"""S24k: a prompt that asks for `[Pasal 1]` on a definition (`generate --cite-pasal-1`),
against the default prompt re-run in the same session, on the 60 and the 40 held-out
questions, with the project's default retrieval (clause chunks, dense, no reranker). The rule
is docs/prereg-s24k-pasal-1-prompt.md, committed and pushed (e8b8d75) before any model ran.

    # a private server: OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0
    # OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=... ollama serve; then
    export OLLAMA_HOST=http://127.0.0.1:11435 OLLAMA_URL=http://127.0.0.1:11435
    OUT=docs/results/pasal-1-prompt/golden CACHE=data/cache/s24k \\
        bash scripts/variants.sh default cite-pasal-1
    OUT=docs/results/pasal-1-prompt/heldout CACHE=data/cache/s24k \\
        GOLDEN=data/golden/heldout.yaml bash scripts/variants.sh default cite-pasal-1
    uv run python scripts/pasal_1_prompt_table.py   # -> docs/results/pasal-1-prompt/summary.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from definition_clauses import chunks_by_label
from generation_table import mcnemar
from heldout_table import floors
from sentences_table import full_answer
from variants_table import cell

from pdp_rag_eval import chunking, evaluate, generate, law

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/results/pasal-1-prompt"
SETS = {"golden": "questions", "heldout": "heldout"}
RUNS = ("default", "cite-pasal-1")
# the registered questions: gold includes Pasal 1 (from the question files)
PASAL_1 = ("id-01", "id-02", "en-01", "en-02", "en-03", "ho-id-19", "ho-en-01", "ho-en-18")
S24D_DEFAULT = ROOT / "docs/results/sentences/default.json"
RECORDED = ("cited", "valid", "grounded", "gold_cited", "citation_precision")


def verdict(
    primary: tuple[int, int, float], guard: tuple[int, int, float], floor_misses: list[str]
) -> str:
    """Rule 4. A test is (right only in the variant, only in the default, p)."""
    if floor_misses:
        return "fails a floor: " + "; ".join(floor_misses)
    if guard[2] < 0.05 and guard[1] > guard[0]:
        return "worse elsewhere"
    if primary[2] < 0.05:
        return "better" if primary[0] > primary[1] else "worse"
    return "no detectable difference"


def test(a: list[bool], b: list[bool]) -> dict[str, Any]:
    x, y, p = mcnemar(a, b)
    return {"only_variant": x, "only_default": y, "p": p}


def forms(rows: dict[str, Any]) -> dict[str, list[str]]:
    """The manipulation check: answers citing a definition as a clause of Pasal 1; citing
    `[Pasal 1]` exactly, as asked; and citing Pasal 1 in any form the check reads so (e.g.
    `[Pasal 1 nomor 5]`)."""
    answered = {i: r for i, r in rows.items() if r.get("answer") is not None}
    return {
        "pasal_1_ayat": sorted(
            i for i, r in answered.items() if any(c.startswith("Pasal 1 ayat ") for c in r["cited"])
        ),
        "pasal_1_exact": sorted(i for i, r in answered.items() if "[Pasal 1]" in r["answer"]),
        "pasal_1_read": sorted(i for i, r in answered.items() if "Pasal 1" in r["cited"]),
    }


def main() -> None:
    pasals = law.load(ROOT / "data/uu-27-2022.txt")
    index = generate.clause_index(pasals)
    n, starts = generate.definition_count(pasals), generate.definition_starts(pasals)
    shown = chunks_by_label(pasals, "structural")
    clauses = chunking.structural(pasals)
    words = {generate.label(c): len(c.text.split("\n", 1)[1].split()) for c in clauses}
    gold = {
        q.id: q.articles
        for name in SETS.values()
        for q in evaluate.load_questions(ROOT / f"data/golden/{name}.yaml", pasals)
    }
    assert tuple(i for i, g in gold.items() if 1 in g) == PASAL_1, "the registered 8"

    summary: dict[str, Any] = {"rule": "docs/prereg-s24k-pasal-1-prompt.md (e8b8d75)"}
    right: dict[str, dict[str, bool]] = {r: {} for r in RUNS}  # recorded check
    read: dict[str, dict[str, bool]] = {r: {} for r in RUNS}  # S24i + S24j readings on
    misses: list[str] = []
    for set_name in SETS:
        reports = {
            r: json.loads((OUT / set_name / f"{r}.json").read_text(encoding="utf-8")) for r in RUNS
        }
        per: dict[str, Any] = {}
        for r, report in reports.items():  # the registered setup and flags
            assert report["retrieval"] == {
                "strategy": "structural",
                "retriever": "dense",
                "reranker": None,
                "k": 5,
            }, (set_name, r)
            assert report.get("variants", []) == ([] if r == "default" else [r]), (set_name, r)
            rows = report["questions"]
            c = cell(report, words)
            for i, row in rows.items():
                if not row["answerable"]:
                    continue
                right[r][i] = generate.valid_gold_citation(row)
                if row.get("answer") is None:
                    read[r][i] = False
                    continue
                hits = [shown[x] for x in row["context"]]
                off = generate.check(row["answer"], hits, index, gold[i])
                bad = [k for k in RECORDED if off[k] != row[k]]
                assert not bad, f"{set_name}/{r} {i}: the check doesn't reproduce {bad}"
                on = generate.check(row["answer"], hits, index, gold[i], n, starts)
                read[r][i] = generate.valid_gold_citation({**row, **on})
            s24i = [  # answers S24i's reading would change: a bare [Pasal N] read as Pasal 1
                i
                for i, row in rows.items()
                if row.get("answer") is not None
                and generate.check(
                    row["answer"], [shown[x] for x in row["context"]], index, gold.get(i), n
                )["read_as_definition"]
            ]
            per[r] = {
                **{k: v for k, v in c.items() if not k.startswith("_")},
                **forms(rows),
                "bare_pasal_n_as_definition": sorted(s24i),
            }
            if r != "default":
                misses += [
                    f"{set_name}: {m}" for m in floors(c["unanswerable_refused"], c["faithfulness"])
                ]
        ids = sorted(i for i, row in reports["default"]["questions"].items() if row["answerable"])
        per["cite-pasal-1"]["mcnemar_valid_gold_citation"] = test(
            [right["cite-pasal-1"][i] for i in ids], [right["default"][i] for i in ids]
        )
        # added after the run, not registered: how much the sentence moved, and S24d's
        # full-answer measure (bare = answered, not a full answer)
        a, b = (reports[r]["questions"] for r in RUNS)
        per["cite-pasal-1"]["answers_changed"] = {
            "n": sum(a[i]["answer"] != b[i]["answer"] for i in a),
            "of": len(a),
            "guard_questions": sum(
                a[i]["answer"] != b[i]["answer"] for i in ids if i not in PASAL_1
            ),
            "guard_of": sum(i not in PASAL_1 for i in ids),
        }
        for r in RUNS:
            rows = reports[r]["questions"]
            per[r]["full_answers"] = sum(full_answer(rows[i]) for i in ids)
            per[r]["bare"] = [i for i in ids if not full_answer(rows[i]) and not rows[i]["refused"]]
        if set_name == "golden":  # the re-run default against S24d's recorded one
            old = json.loads(S24D_DEFAULT.read_text(encoding="utf-8"))["questions"]
            new = reports["default"]["questions"]
            per["default"]["against_s24d"] = {
                "same_context": sum(old[i]["context"] == new[i]["context"] for i in new),
                "same_answer": sum(old[i]["answer"] == new[i]["answer"] for i in new),
                "differs": sorted(i for i in new if old[i]["answer"] != new[i]["answer"]),
                "of": len(new),
                "s24d_valid_gold_citation": sum(generate.valid_gold_citation(old[i]) for i in ids),
            }
        summary[set_name] = per

    others = sorted(i for i in right["default"] if i not in PASAL_1)
    assert len(others) == 92, len(others)

    def pair(scores: dict[str, dict[str, bool]], qs: list[str] | tuple[str, ...]) -> Any:
        return test([scores["cite-pasal-1"][i] for i in qs], [scores["default"][i] for i in qs])

    primary, guard = pair(right, PASAL_1), pair(right, others)
    summary["primary"] = {
        **primary,
        "questions": {i: [right["default"][i], right["cite-pasal-1"][i]] for i in PASAL_1},
    }
    summary["guard"] = {
        **guard,
        "only_variant_ids": [
            i for i in others if right["cite-pasal-1"][i] and not right["default"][i]
        ],
        "only_default_ids": [
            i for i in others if right["default"][i] and not right["cite-pasal-1"][i]
        ],
    }
    summary["with_s24i_and_s24j_readings"] = {
        "primary": {
            **pair(read, PASAL_1),
            "questions": {i: [read["default"][i], read["cite-pasal-1"][i]] for i in PASAL_1},
        },
        "guard": pair(read, others),
    }
    summary["floor_misses"] = misses
    summary["verdict"] = verdict(
        tuple(primary.values()),
        tuple(guard.values()),
        misses,
    )
    body = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (OUT / "summary.json").write_text(body, encoding="utf-8", newline="\n")
    print(json.dumps({k: summary[k] for k in ("primary", "guard", "verdict")}, indent=1))


if __name__ == "__main__":
    main()
