"""S24l: a prompt that calibrates refusal (`generate --calibrate-refusal`) against a control
sentence of the same word count (`generate --control-sentence`), with the default prompt re-run
in the same session, on the 60 and the 40 held-out questions, with the project's default
retrieval (clause chunks, dense, no reranker). The rule is docs/prereg-s24l-refusal-prompt.md,
committed and pushed (602c70e) before any model ran.

    # a private server: OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0
    # OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=... ollama serve; then
    export OLLAMA_HOST=http://127.0.0.1:11435 OLLAMA_URL=http://127.0.0.1:11435
    OUT=docs/results/refusal-prompt/golden CACHE=data/cache/s24l \\
        bash scripts/variants.sh default calibrate-refusal control-sentence
    OUT=docs/results/refusal-prompt/heldout CACHE=data/cache/s24l \\
        GOLDEN=data/golden/heldout.yaml \\
        bash scripts/variants.sh default calibrate-refusal control-sentence
    uv run python scripts/refusal_prompt_table.py   # -> docs/results/refusal-prompt/summary.json

The runs themselves were made in two passes (all answers, then the judge alone; the README's
"How it ran" has the commands); at temperature 0 the commands above should give the same.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generation_table import mcnemar
from heldout_table import floors
from sentences_table import full_answer
from variants_table import cell

from pdp_rag_eval import chunking, generate, law

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/results/refusal-prompt"
SETS = ("golden", "heldout")
RUNS = ("default", "calibrate-refusal", "control-sentence")
S24K = ROOT / "docs/results/pasal-1-prompt"  # the last default runs of this setup
NO_CLAUSE_LIMIT = 3  # guard 3: this many more answers without the gold clause fails it


def verdict(
    primary: tuple[int, int, float],
    citations: tuple[int, int, float],
    no_clause_extra: int,
    floor_misses: list[str],
) -> str:
    """Rule 5. The primary is (refused only under calibrate, only under control, p); the
    citation guard (right only under calibrate, only under control, p); no_clause_extra is
    calibrate's answers minus control's on the questions without the gold clause."""
    if floor_misses:
        return "fails a floor: " + "; ".join(floor_misses)
    if citations[2] < 0.05 and citations[1] > citations[0]:
        return "worse on citations"
    if no_clause_extra >= NO_CLAUSE_LIMIT:
        return "answers without the gold clause"
    if primary[2] < 0.05:
        return "better" if primary[1] > primary[0] else "worse"
    return "no detectable difference"


def test(a: list[bool], b: list[bool]) -> dict[str, Any]:
    x, y, p = mcnemar(a, b)
    return {"only_first": x, "only_second": y, "p": p}


def refused(row: dict[str, Any]) -> bool:
    return bool(row.get("refused"))


def whole_refusal(row: dict[str, Any]) -> bool:
    """Added after the run (review), not registered: the whole reply is a refusal line, not an
    answer that also contains one (`generate.refused`, the registered measure)."""
    norm = generate._words(row.get("answer") or "")  # the registered measure's normalising
    return norm in {generate._words(line) for line in generate.REFUSAL.values()}


def main() -> None:
    clauses = chunking.structural(law.load(ROOT / "data/uu-27-2022.txt"))
    words = {generate.label(c): len(c.text.split("\n", 1)[1].split()) for c in clauses}
    # the answerable questions of both sets, by run (the 10 unanswerable ids are in both sets)
    rows: dict[str, dict[str, dict[str, Any]]] = {r: {} for r in RUNS}
    summary: dict[str, Any] = {"rule": "docs/prereg-s24l-refusal-prompt.md (602c70e)"}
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
            assert report["judge"] == "ollama:qwen2.5:14b-8k", (set_name, r)
            qs = report["questions"]
            assert not [i for i, x in qs.items() if x["error"] or x.get("judge_error")], (
                set_name,
                r,
            )
            assert not set(rows[r]) & {i for i, x in qs.items() if x["answerable"]}, (set_name, r)
            rows[r].update({i: x for i, x in qs.items() if x["answerable"]})
            c = cell(report, words)
            per[r] = {k: v for k, v in c.items() if not k.startswith("_")}
            if r == "calibrate-refusal":
                misses += [
                    f"{set_name}: {m}" for m in floors(c["unanswerable_refused"], c["faithfulness"])
                ]
        base = reports["default"]["questions"]
        for r in RUNS:  # retrieval doesn't depend on the prompt
            assert all(reports[r]["questions"][i]["context"] == base[i]["context"] for i in base)
        for r in RUNS[1:]:
            q = reports[r]["questions"]
            per[r]["answers_changed_from_default"] = {
                "n": sum(q[i]["answer"] != base[i]["answer"] for i in base),
                "of": len(base),
            }
        ids = sorted(i for i, row in base.items() if row["answerable"])
        for r in RUNS:
            q = reports[r]["questions"]
            per[r]["full_answers"] = sum(full_answer(q[i]) for i in ids)
            for name, gold_in in (("gold_clause_shown", True), ("gold_clause_not_shown", False)):
                group = [i for i in ids if base[i]["gold_clause_retrieved"] is gold_in]
                per[r][f"refused_{name}"] = sorted(i for i in group if refused(q[i]))
                per[r][f"of_{name}"] = len(group)
                if r != "default":  # reported, not part of the rule
                    per[r][f"mcnemar_refused_{name}_against_default"] = test(
                        [refused(q[i]) for i in group], [refused(base[i]) for i in group]
                    )
        # added after the run (review), not registered: how far the two sentences' answers differ
        cal_q, con_q = (reports[r]["questions"] for r in RUNS[1:])
        per["control-sentence"]["answers_differ_from_calibrate"] = {
            "n": sum(cal_q[i]["answer"] != con_q[i]["answer"] for i in base),
            "of": len(base),
        }
        # the re-run default against S24k's default (same setup, same prompt)
        old = json.loads((S24K / set_name / "default.json").read_text(encoding="utf-8"))
        old_q = old["questions"]
        per["default"]["against_s24k"] = {
            "same_context": sum(old_q[i]["context"] == base[i]["context"] for i in base),
            "same_answer": sum(old_q[i]["answer"] == base[i]["answer"] for i in base),
            "differs": sorted(i for i in base if old_q[i]["answer"] != base[i]["answer"]),
            "of": len(base),
            "s24k_valid_gold_citation": sum(generate.valid_gold_citation(old_q[i]) for i in ids),
        }
        summary[set_name] = per

    base = rows["default"]
    answerable = sorted(base)
    shown = [i for i in answerable if base[i]["gold_clause_retrieved"]]
    not_shown = [i for i in answerable if not base[i]["gold_clause_retrieved"]]
    assert (len(answerable), len(shown), len(not_shown)) == (100, 87, 13)

    def refusals(a: str, b: str, qs: list[str]) -> dict[str, Any]:
        return test([refused(rows[a][i]) for i in qs], [refused(rows[b][i]) for i in qs])

    def citations(a: str, b: str) -> dict[str, Any]:
        return test(
            [generate.valid_gold_citation(rows[a][i]) for i in answerable],
            [generate.valid_gold_citation(rows[b][i]) for i in answerable],
        )

    cal, con = "calibrate-refusal", "control-sentence"
    primary = refusals(cal, con, shown)
    guard_citations = citations(cal, con)
    answered = {r: sum(not refused(rows[r][i]) for i in not_shown) for r in RUNS}
    summary["primary"] = {
        "measure": "refused, the 87 answerable questions with the gold clause in the context",
        "first": cal,
        "second": con,
        **primary,
        "refused": {r: sum(refused(rows[r][i]) for i in shown) for r in RUNS},
    }
    summary["guard_citations"] = {
        "measure": "valid gold citation, the 100 answerable questions",
        "first": cal,
        "second": con,
        **guard_citations,
        "valid_gold_citation": {
            r: sum(generate.valid_gold_citation(rows[r][i]) for i in answerable) for r in RUNS
        },
    }
    summary["guard_no_gold_clause"] = {
        "measure": "answered (not refused), the 13 answerable questions without the gold clause",
        "answered": answered,
        "calibrate_minus_control": answered[cal] - answered[con],
        "limit": NO_CLAUSE_LIMIT,
    }
    summary["floor_misses"] = misses
    summary["verdict"] = verdict(
        (primary["only_first"], primary["only_second"], primary["p"]),
        (guard_citations["only_first"], guard_citations["only_second"], guard_citations["p"]),
        answered[cal] - answered[con],
        misses,
    )

    # reported, not part of the rule
    def moved(a: str, b: str, qs: list[str]) -> list[dict[str, Any]]:
        """Questions answered under a and refused under b: does the answer hold up?"""
        return [
            {
                "id": i,
                "valid_gold_citation": generate.valid_gold_citation(rows[a][i]),
                "faithfulness": (rows[a][i].get("judge") or {}).get("faithfulness"),
            }
            for i in qs
            if refused(rows[b][i]) and not refused(rows[a][i])
        ]

    summary["reported"] = {
        "refusals_against_default": {
            r: {
                "gold_clause_shown": refusals(r, "default", shown),
                "gold_clause_not_shown": refusals(r, "default", not_shown),
            }
            for r in RUNS[1:]
        },
        "citations_against_default": {r: citations(r, "default") for r in RUNS[1:]},
        "answered_only_under_calibrate": moved(cal, con, answerable),
        "answered_only_under_control": moved(con, cal, answerable),
        # added after the run (review): guard 3 with a refusal counted only when it is the
        # whole reply (calibrate's id-27 answers and also contains the refusal line)
        "answered_no_gold_clause_whole_reply_refusals": {
            r: sum(not whole_refusal(rows[r][i]) for i in not_shown) for r in RUNS
        },
    }
    body = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (OUT / "summary.json").write_text(body, encoding="utf-8", newline="\n")
    print(json.dumps({k: summary[k] for k in ("primary", "verdict")}, indent=1))


if __name__ == "__main__":
    main()
