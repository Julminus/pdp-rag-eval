"""What's next 2: a BM25 weight below 1 in the hybrid, chosen on the 60 golden questions and
tested on the 40 held-out ones. Retrieval only: no generator, no judge. This rule was
committed before any retrieval ran on the 40 for it (S24h, 2026-12-14).

    W="0 0.25 0.5 0.75 1"; RR="--rerank BAAI/bge-reranker-v2-m3"; D=docs/results/bm25-weight
    for w in $W; do uv run --extra rerank pdp-rag evaluate --strategies structural \\
        --retrievers dense hybrid --bm25-weight $w $RR --out $D/questions-w$w.json; done
    uv run python scripts/bm25_weight.py select     # the choice, committed before the 40
    for w in $W; do uv run --extra rerank pdp-rag evaluate --strategies structural \\
        --retrievers dense hybrid --bm25-weight $w $RR --golden data/golden/heldout.yaml \\
        --cache data/cache/s24f --out $D/heldout-w$w.json; done
    uv run python scripts/bm25_weight.py confirm    # the tests

The rule:
1. The hybrid fuses dense and BM25 by reciprocal rank fusion, each list 50 deep:
   score = 1 / (60 + dense rank) + w / (60 + BM25 rank). w = 1 is the hybrid measured so far;
   w = 0 ranks exactly as dense. The grid is w in 0, 0.25, 0.5, 0.75, 1. Clause chunks only,
   bge-m3 for dense, the top 10 kept as `pdp-rag evaluate` does, in two settings: without a
   reranker, and with BAAI/bge-reranker-v2-m3 over the top 20.
2. Check first: on the 60, w = 1 must give matrix-s22.json's clause hybrid cells and w = 0
   its clause dense cells, question by question (top 5 and hit@3), in both settings. If not,
   stop before the 40 and find out why.
3. The choice, on the 60 (data/golden/questions.yaml), for each setting on its own:
   a. the weight (primary): the w with the highest mean hit@3 (article level, the README's
      measure) over the 60; a tie goes to the lower weight;
   b. a weight per language (secondary): the same rule on the 30 English questions alone,
      and on the 30 Indonesian ones alone, using each question's labelled language (a
      deployed version would need a language detector).
   `select` writes the choice to selection.json, which is committed before any retrieval
   on the 40.
4. The tests, on the 40 held-out questions (data/golden/heldout.yaml), for each setting:
   each chosen configuration against dense, and against the plain hybrid (w = 1), on hit@3
   question by question, by the exact two-sided McNemar test. hit@5, MRR and the clause-level
   hit@3 are reported, not tested. A configuration whose weights are all 0 is dense (the
   same ranking): its test against dense isn't run, and "the 60 chose dense" is the result.
   One whose weights are all 1 is the plain hybrid, and likewise.
5. The decision. An answer-level test of a BM25 weight is justified only if a chosen
   configuration with some weight above 0 beats dense on hit@3 on the 40 with p < 0.0125
   (0.05 split over the at most four tests against dense: two configurations, two settings),
   with more questions right only in it. On 40 questions that needs at least 8 to 0, 10 to 1
   or 13 to 2. Otherwise no answer-level test. The tests against the plain hybrid are read at
   0.05 and decide nothing: the plain hybrid's loss on English questions is known (S20,
   S24c), so beating it says only that a smaller weight loses less.
6. Whatever the result, no default changes in this session: `--bm25-weight` defaults to 1,
   and `generate` keeps dense. Retrieval alone can't change the answer default, which was
   chosen on answers.
7. After the tests, every other weight on the 40 is reported too, as exploratory: which
   weight the 40 would have chosen, not a test.

What the 40 have already been used for: S24f answered them once (clause/dense with the
reranker, k = 5), so that setup's top 5 on the 40 is known to whoever wrote this rule (a gold
clause in the top 5 for 36 of 40; id-03's Pasal 28 and id-11's Pasal 52 not retrieved). No
BM25 or hybrid ranking, and no dense ranking without the reranker, has been computed on the
40. The weight is chosen on the 60 by the mechanical rule above, so nothing seen on the 40
can steer it. What that use does contaminate: the comparator's results on the 40 were known
when the rule was written (including the choice to test both settings, hence the
correction), and after this test the 40 are no longer fresh for retrieval: a later choice
made by looking at these results would need new questions.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from statistics import mean
from typing import Any

from generation_table import mcnemar

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/results/bm25-weight"
GRID = (0.0, 0.25, 0.5, 0.75, 1.0)
SETTINGS = ("", "+rerank")
ALPHA_DENSE = 0.05 / 4
DESCRIBED = ("hit@3", "hit@5", "mrr", "clause_hit@3")

Rows = dict[str, dict[str, float]]  # question id -> its scores


def lang(qid: str) -> str:
    """id-01, en-01, ho-id-01 -> id, en, id."""
    code = qid.split("-")[-2]
    assert code in ("id", "en"), qid
    return code


def cell(path: Path, retriever: str, setting: str, strategy: str = "structural") -> Rows:
    report = json.loads(path.read_text(encoding="utf-8"))
    rows: Rows = report["results"][f"{strategy}/{retriever}{setting}"]["questions"]
    return rows


def runs(prefix: str, setting: str) -> tuple[Rows, dict[float, Rows]]:
    """Dense, and the hybrid at each weight, from the files `evaluate` wrote."""
    files = {w: OUT / f"{prefix}-w{w:g}.json" for w in GRID}
    return cell(files[1.0], "dense", setting), {
        w: cell(f, "hybrid", setting) for w, f in files.items()
    }


def choose(by_weight: dict[float, Rows], ids: list[str]) -> float:
    """The weight with the highest mean hit@3 over `ids`; a tie goes to the lower weight."""
    hit3 = {w: mean(rows[q]["hit@3"] for q in ids) for w, rows in by_weight.items()}
    return min(w for w in hit3 if hit3[w] == max(hit3.values()))


def combine(by_weight: dict[float, Rows], weights: dict[str, float]) -> Rows:
    """Each question's scores at its language's weight."""
    any_run = by_weight[GRID[0]]
    return {q: by_weight[weights[lang(q)]][q] for q in any_run}


def compare(a: Rows, b: Rows) -> dict[str, Any]:
    ids = sorted(a)
    only_a, only_b, p = mcnemar(
        [a[q]["hit@3"] == 1 for q in ids], [b[q]["hit@3"] == 1 for q in ids]
    )
    return {"only_this": only_a, "only_other": only_b, "p": round(p, 4)}


def describe(rows: Rows) -> dict[str, float]:
    some = next(iter(rows.values()))  # clause_hit@3 exists for clause chunks only
    out = {m: round(mean(r[m] for r in rows.values()), 4) for m in DESCRIBED if m in some}
    for code in ("id", "en"):
        out[f"hit@3 {code}"] = round(
            mean(r["hit@3"] for q, r in rows.items() if lang(q) == code), 4
        )
    return out


def check_reproduces(dense: Rows, by_weight: dict[float, Rows], setting: str) -> list[str]:
    """Step 2: w = 1 is the saved hybrid cell and w = 0 the saved dense cell."""
    saved = json.loads((ROOT / "docs/results/matrix-s22.json").read_text(encoding="utf-8"))
    problems = []
    for name, ours in (("hybrid", by_weight[1.0]), ("dense", by_weight[0.0]), ("dense", dense)):
        theirs = saved["results"][f"structural/{name}{setting}"]["questions"]
        for q, row in theirs.items():
            if (ours[q]["top5"], ours[q]["hit@3"]) != (row["top5"], row["hit@3"]):
                problems.append(f"{name}{setting} {q}: {ours[q]['top5']} != {row['top5']}")
    return problems


def select() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for setting in SETTINGS:
        dense, by_weight = runs("questions", setting)
        problems = check_reproduces(dense, by_weight, setting)
        if problems:
            raise SystemExit("step 2 failed:\n" + "\n".join(problems))
        ids = sorted(dense)
        per_lang = {c: choose(by_weight, [q for q in ids if lang(q) == c]) for c in ("en", "id")}
        out[setting or "plain"] = {
            "weight": choose(by_weight, ids),
            "per_language": per_lang,
            "hit@3_by_weight": {
                f"{w:g}": {
                    "all": round(mean(by_weight[w][q]["hit@3"] for q in ids), 4),
                    **{
                        c: round(mean(by_weight[w][q]["hit@3"] for q in ids if lang(q) == c), 4)
                        for c in ("en", "id")
                    },
                }
                for w in GRID
            },
            "dense": describe(dense),
        }
    return out


def confirm(selection: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for setting in SETTINGS:
        chosen = selection[setting or "plain"]
        dense, by_weight = runs("heldout", setting)
        configs = {
            "weight": {"en": chosen["weight"], "id": chosen["weight"]},
            "per_language": chosen["per_language"],
        }
        tested: dict[str, Any] = {}
        for name, weights in configs.items():
            rows = combine(by_weight, weights)
            ws = set(weights.values())
            vs_dense = None if ws == {0.0} else compare(rows, dense)
            tested[name] = {
                "weights": weights,
                **describe(rows),
                "vs_dense": vs_dense,
                "vs_plain_hybrid": None if ws == {1.0} else compare(rows, by_weight[1.0]),
                "justifies_answer_test": bool(
                    vs_dense
                    and vs_dense["only_this"] > vs_dense["only_other"]
                    and vs_dense["p"] < ALPHA_DENSE
                ),
            }
        out[setting or "plain"] = {
            "dense": describe(dense),
            "plain_hybrid": describe(by_weight[1.0]),
            "chosen": tested,
            "exploratory_by_weight": {f"{w:g}": describe(by_weight[w]) for w in GRID},
        }
    out["decision"] = (
        "answer-level test justified"
        if any(c["justifies_answer_test"] for s in out.values() for c in s["chosen"].values())
        else "no answer-level test"
    )
    return out


def main(stage: str) -> None:
    if stage == "select":
        result = select()
        path = OUT / "selection.json"
    elif stage == "confirm":
        result = confirm(json.loads((OUT / "selection.json").read_text(encoding="utf-8")))
        path = OUT / "summary.json"
    else:
        raise SystemExit("usage: bm25_weight.py select|confirm")
    path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
