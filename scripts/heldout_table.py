"""What's next, items 1 and 2: neighbour context and a full-sentences prompt that keeps its
bracketed citations, each tested against the default prompt on 40 NEW questions, by a rule
committed with the questions and the prompt's wording, before any model saw either.

    OLLAMA_HOST=http://127.0.0.1:11435 OLLAMA_URL=http://127.0.0.1:11435 RERANK=1 \\
        OUT=docs/results/heldout CACHE=data/cache/s24f GOLDEN=data/golden/heldout.yaml \\
        bash scripts/variants.sh default neighbours cited-sentences   # in this order
    uv run python scripts/heldout_table.py                             # the table, verdicts

The variants (`pdp-rag generate` flags; everything else as the default):
- neighbours: `--neighbours` (S24b), each retrieved clause shown with the rest of its
  article.
- cited-sentences: `--cited-sentences`, new: one sentence added to the system prompt after
  the citation rules and before the refusal line (where `--sentences` goes), in the
  question's language:
  - en: "Write the answer in full sentences that say what the law provides, and end each
    sentence with the label of the excerpt that supports it in square brackets, like
    [Pasal 20 ayat 2]; a citation on its own is not an answer, and an article named
    without square brackets is not a citation."
  - id: "Tulis jawaban dalam kalimat lengkap yang menyebutkan isi ketentuannya, dan akhiri
    setiap kalimat dengan label kutipan yang mendukungnya di dalam kurung siku, seperti
    [Pasal 20 ayat 2]; sitasi saja bukan jawaban, dan pasal yang disebut tanpa kurung siku
    bukan sitasi."

The rule:
1. The questions are the 40 in data/golden/heldout.yaml (20 Indonesian, 20 English),
   written by Claude for this test and committed with this rule, before any model answered
   them, plus the 10 unanswerable questions of data/golden/unanswerable.yaml (not new; used
   only for the refusal floor).
2. The setup is the matrix's pick (README, "The rule's pick"): clause chunks, dense
   retrieval, the reranker BAAI/bge-reranker-v2-m3 over the top 20, k = 5, qwen2.5:7b-8k
   answering and qwen2.5:14b-8k judging at an 8,192-token context, temperature 0, seed 0.
   This departs from S24b and S24d, which measured on the project's default (the same
   without the reranker); the pick is the setup the matrix chose, and it hasn't been run
   on new questions before.
3. Three runs in one session, in this order: default, neighbours, cited-sentences, on one
   private Ollama server (port 11435, LLAMA_ARG_CACHE_RAM=0, no prompt cache), replies in a
   cache of their own (data/cache/s24f), both models unloaded before each run, so each
   run's answers come from one fresh load of the generator and its grades from one fresh
   load of the judge. The questions' embeddings are made once, before the first run. If
   the memory watchdog stops or unloads anything during a run, all three runs' replies are
   thrown away and all three are made again.
4. Comparison A, neighbours against default. The measure is valid gold citation
   (`generate.valid_gold_citation`, the S22/S24b measure) on the 40, compared question by
   question by the exact two-sided McNemar test (`generation_table.mcnemar`). Verdict, in
   this order: "fails a floor" if it refuses fewer than 9 of the 10 unanswerable questions
   or its answers average under 4.5 on the judge's faithfulness; "better" if p < 0.05 with
   more questions right only in the variant; "worse" if p < 0.05 the other way; otherwise
   "no detectable difference".
5. Comparison B, cited-sentences against default. The measure is a full answer (the S24d
   measure: not refused, at least 5 words, runs of `\\w`, outside its square brackets) on
   the 40, by the same test. Two guards: (a) valid gold citation by the same test; (b)
   bracket-less answers: golden questions answered, not refused, with no citation in
   square brackets. Verdict, in this order: "fails a floor" (as in 4); "worse: fewer valid
   gold citations" if (a) is p < 0.05 with more right only in the default; "worse: drops
   brackets" if the variant has more than 2 bracket-less answers beyond the default's (an
   absolute count, because a paired test on 40 can't see a loss this size: S24d's 1 to 10
   would trip it, 9 to 0 being the only way to reach p < 0.05 there); "better" if full
   answers are p < 0.05 with more only in the variant; "worse: fewer full answers" if
   p < 0.05 the other way; otherwise "no detectable difference".
6. Two comparisons, each at 0.05, no correction for the pair. Known before the run: a pass
   needs nearly one-sided changes (6 to 0 gives p = 0.031, 7 to 1 p = 0.070, 8 to 1
   p = 0.039); S24b's neighbours result, 6 to 1, would not pass here either; and B can
   only pass if the default leaves at least 6 of the 40 bare or refused.
7. Only "better" is a pass. The code default doesn't change in this session whatever the
   verdicts (the gate's recordings depend on it). A pass for neighbours confirms on new
   questions what S24b saw on the 60: the README then recommends `--neighbours`, and making
   it the default (re-recording the gate) is left to a later session. A pass for
   cited-sentences is this wording's first test: it becomes a candidate, as S24d's did.
   Anything else: the variant is not recommended.
8. The result is reported whatever it shows. Expectation, written before the run and not
   part of the rule: neighbours ahead by a few questions but not significantly;
   cited-sentences fixes most bare answers and keeps its brackets within the guard.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generation_table import mcnemar
from sentences_table import full_answer
from variants_table import cell

from pdp_rag_eval import chunking, generate, law

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/results/heldout"
RUNS = ("default", "neighbours", "cited-sentences")


def bracketless(row: dict[str, Any]) -> bool:
    """Guard (b): answered, not refused, and not one citation in square brackets."""
    return row.get("answer") is not None and not row["refused"] and not row["cited"]


def floors(refused: int, faithfulness: float | None) -> list[str]:
    out = []
    if refused < 9:
        out.append(f"refuses {refused} of 10 unanswerable (floor 9)")
    if (faithfulness or 0) < 4.5:
        out.append(f"faithfulness {faithfulness} (floor 4.5)")
    return out


def verdict_a(valid: tuple[int, int, float], refused: int, faithfulness: float | None) -> str:
    """Rule 4. A test is (right only in the variant, only in the default, p)."""
    if f := floors(refused, faithfulness):
        return "fails a floor: " + "; ".join(f)
    if valid[2] < 0.05:
        return "better" if valid[0] > valid[1] else "worse"
    return "no detectable difference"


def verdict_b(
    full: tuple[int, int, float],
    valid: tuple[int, int, float],
    extra_bracketless: int,
    refused: int,
    faithfulness: float | None,
) -> str:
    """Rule 5."""
    if f := floors(refused, faithfulness):
        return "fails a floor: " + "; ".join(f)
    if valid[2] < 0.05 and valid[1] > valid[0]:
        return "worse: fewer valid gold citations"
    if extra_bracketless > 2:
        return "worse: drops brackets"
    if full[2] < 0.05:
        return "better" if full[0] > full[1] else "worse: fewer full answers"
    return "no detectable difference"


def main() -> None:
    clauses = chunking.structural(law.load(ROOT / "data/uu-27-2022.txt"))
    words = {generate.label(c): len(c.text.split("\n", 1)[1].split()) for c in clauses}
    reports = {n: json.loads((OUT / f"{n}.json").read_text(encoding="utf-8")) for n in RUNS}
    for name, report in reports.items():  # rule 2: the pick, and the right flags
        assert report["retrieval"]["reranker"] == "BAAI/bge-reranker-v2-m3", name
        assert report.get("variants", []) == ([] if name == "default" else [name]), name
    summary: dict[str, Any] = {"rule": __doc__.split("The rule:", 1)[1].strip()}
    base_rows = reports["default"]["questions"]
    golden = sorted(i for i, r in base_rows.items() if r["answerable"])
    assert len(golden) == 40, len(golden)
    base = cell(reports["default"], words)
    base_full = [full_answer(base_rows[i]) for i in golden]
    base_bl = sum(bracketless(base_rows[i]) for i in golden)
    keys = ("only_variant", "only_default", "p")
    print(
        "| Run | Valid gold citation | Only this / only default | p | Full answers "
        "| Only this / only default | p | Bare | No brackets | Refused (golden) "
        "| Refused (unanswerable) | Faithfulness | Helpfulness | Words shown | Verdict |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, report in reports.items():
        rows = report["questions"]
        assert sorted(i for i, r in rows.items() if r["answerable"]) == golden, name
        c = cell(report, words)
        full = [full_answer(rows[i]) for i in golden]
        out = {k: v for k, v in c.items() if not k.startswith("_")}
        out["full_answers"] = sum(full)
        out["bare"] = [
            i for i, f in zip(golden, full, strict=True) if not f and not rows[i]["refused"]
        ]
        out["bracketless"] = [i for i in golden if bracketless(rows[i])]
        out["gold_clause_retrieved"] = sum(bool(rows[i]["gold_clause_retrieved"]) for i in golden)
        v, g_part, f_part = "-", "- | -", "- | -"
        if name != "default":
            g_test, f_test = mcnemar(c["_right"], base["_right"]), mcnemar(full, base_full)
            pair = list(zip(golden, c["_right"], base["_right"], strict=True))
            out["mcnemar_valid_gold_citation"] = dict(zip(keys, g_test, strict=True))
            out["mcnemar_full_answers"] = dict(zip(keys, f_test, strict=True))
            out["valid_only_in_variant"] = [i for i, a, b in pair if a and not b]
            out["valid_only_in_default"] = [i for i, a, b in pair if b and not a]
            refused, faith = c["unanswerable_refused"], c["faithfulness"]
            if name == "neighbours":
                v = verdict_a(g_test, refused, faith)
            else:
                v = verdict_b(f_test, g_test, len(out["bracketless"]) - base_bl, refused, faith)
            out["verdict"] = v
            g_part = f"{g_test[0]} / {g_test[1]} | {g_test[2]:.3f}"
            f_part = f"{f_test[0]} / {f_test[1]} | {f_test[2]:.3f}"
        print(
            f"| {name} | {c['valid_gold_citation']}/40 | {g_part} | {sum(full)}/40 | {f_part} "
            f"| {len(out['bare'])} | {len(out['bracketless'])} | {c['golden_refused']} "
            f"| {c['unanswerable_refused']}/10 | {c['faithfulness']} | {c['helpfulness']} "
            f"| {c['words_shown']} | {v} |"
        )
        summary[name] = out
    body = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (OUT / "summary.json").write_text(body, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
