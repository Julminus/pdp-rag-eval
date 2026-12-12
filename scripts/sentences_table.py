"""What's next, item 2 (first half): a system prompt that asks for full sentences, measured on
its own against the default prompt, by a rule committed before any answer of it existed.

    OLLAMA_HOST=http://127.0.0.1:11435 OUT=docs/results/sentences CACHE=data/cache/s24d \\
        bash scripts/variants.sh default sentences    # the two runs, in this order
    uv run python scripts/sentences_table.py          # the table and the verdict

The variant (`pdp-rag generate --sentences`; everything else as the default): one sentence
added to the system prompt after the citation rules and before the refusal line, in the
question's language:
- en: "Write the answer in full sentences that say what the law provides; a citation on its
  own is not an answer."
- id: "Tulis jawaban dalam kalimat lengkap yang menyebutkan isi ketentuannya; sitasi saja
  bukan jawaban."

The rule:
1. The setup is the default's, as in docs/results/generation-s22/structural-dense.json and
   the S24b variants: clause chunks, dense retrieval, no reranker, k = 5, qwen2.5:7b-8k
   answering and qwen2.5:14b-8k judging at an 8,192-token context, temperature 0, seed 0.
2. The baseline is the default prompt re-run in the same session, not the recorded file:
   both runs on one private Ollama server (port 11435, LLAMA_ARG_CACHE_RAM=0, so no prompt
   cache; the main server's 8 GB prompt cache changes replies, llm-evalkit S6f/S6g), with
   replies cached in a cache of their own (so neither reuses the main server's replies).
   The default runs first, then the variant; both models are unloaded before each run, so
   each run's answers come from one fresh load of the generator and its grades from one
   fresh load of the judge. The recorded structural-dense.json is compared with the re-run
   only as a reproducibility check, outside the verdict. If the memory watchdog stops or
   unloads anything during a run, that run's replies are thrown away and both runs are
   made again.
3. The measure is a full answer on each of the 60 golden questions: an answer that isn't a
   refusal and has at least 5 words (runs of letters or digits) outside its square brackets
   (the README's "fewer than 5 words outside their citations"; 6 bare answers and 6
   refusals in structural-dense.json). It is compared with the baseline question by question
   by the exact two-sided McNemar test (`generation_table.mcnemar`).
4. Valid gold citation (`generate.valid_gold_citation`, the S22 and S24b measure) on the same
   60 is the guard, by the same test.
5. The verdict, in this order: "fails a floor" if it refuses fewer than 9 of the 10
   unanswerable questions or its answers average under 4.5 on the judge's faithfulness;
   "worse" if valid gold citation is p < 0.05 with more questions right only in the
   baseline; "better" if full answers are p < 0.05 with more only in the variant; "worse"
   if full answers are p < 0.05 the other way; otherwise "no detectable difference". Only
   "better" is a pass; anything else is reported as a fail.
6. One test at 0.05, no correction. With about 6 bare answers in the default, a pass needs
   nearly all of them fixed and almost nothing broken (6 to 0 discordant gives p = 0.031,
   7 to 1 gives p = 0.070): known before the run.
7. The default prompt stays the default whatever the verdict (the gate's recordings depend
   on it); a pass makes the variant a candidate, to be confirmed on new questions.
8. The result is reported whatever it shows. Expectation, written before the run and not
   part of the rule: bare answers fall from about 6 to 0-2, valid gold citation moves by at
   most 3, helpfulness rises.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generation_table import mcnemar
from variants_table import cell

from pdp_rag_eval import chunking, generate, law

ROOT = Path(__file__).resolve().parent.parent
RECORDED = ROOT / "docs/results/generation-s22/structural-dense.json"
OUT = ROOT / "docs/results/sentences"


def full_answer(row: dict[str, Any]) -> bool:
    """Rule 3: answered, not refused, at least 5 words outside its square brackets."""
    answer = row.get("answer")
    if answer is None or row["refused"]:
        return False
    return len(re.findall(r"\w+", generate.BRACKET.sub(" ", answer))) >= 5


def verdict(
    full: tuple[int, int, float],
    valid: tuple[int, int, float],
    refused: int,
    faithfulness: float | None,
) -> str:
    """Rule 5. Each test is (right only in the variant, only in the baseline, p)."""
    floors = []
    if refused < 9:
        floors.append(f"refuses {refused} of 10 unanswerable (floor 9)")
    if (faithfulness or 0) < 4.5:
        floors.append(f"faithfulness {faithfulness} (floor 4.5)")
    if floors:
        return "fails a floor: " + "; ".join(floors)
    if valid[2] < 0.05 and valid[1] > valid[0]:
        return "worse: fewer valid gold citations"
    if full[2] < 0.05:
        return "better" if full[0] > full[1] else "worse: fewer full answers"
    return "no detectable difference"


def main() -> None:
    clauses = chunking.structural(law.load(ROOT / "data/uu-27-2022.txt"))
    words = {generate.label(c): len(c.text.split("\n", 1)[1].split()) for c in clauses}
    reports = {
        n: json.loads((OUT / f"{n}.json").read_text(encoding="utf-8"))
        for n in ("default", "sentences")
    }
    summary: dict[str, Any] = {"rule": __doc__.split("The rule:", 1)[1].strip()}
    base_rows = reports["default"]["questions"]
    golden = sorted(i for i, r in base_rows.items() if r["answerable"])
    base_full = [full_answer(base_rows[i]) for i in golden]
    base = cell(reports["default"], words)
    print(
        "| Setup | Full answers | Only this / only default | p | Bare | Valid gold citation "
        "| Only this / only default | p | Refused (golden) | Refused (unanswerable) "
        "| Faithfulness | Helpfulness | Verdict |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, report in reports.items():
        rows = report["questions"]
        assert sorted(i for i, r in rows.items() if r["answerable"]) == golden
        c = cell(report, words)
        full = [full_answer(rows[i]) for i in golden]
        out = {k: v for k, v in c.items() if not k.startswith("_")}
        out["full_answers"] = sum(full)
        out["bare"] = [
            i for i, f in zip(golden, full, strict=True) if not f and not rows[i]["refused"]
        ]
        v, f_part, g_part = "-", "- | -", "- | -"
        if name != "default":
            f_test, g_test = mcnemar(full, base_full), mcnemar(c["_right"], base["_right"])
            v = verdict(f_test, g_test, c["unanswerable_refused"], c["faithfulness"])
            keys = ("only_variant", "only_default", "p")
            out["mcnemar_full_answers"] = dict(zip(keys, f_test, strict=True))
            out["mcnemar_valid_gold_citation"] = dict(zip(keys, g_test, strict=True))
            out["verdict"] = v
            f_part = f"{f_test[0]} / {f_test[1]} | {f_test[2]:.3f}"
            g_part = f"{g_test[0]} / {g_test[1]} | {g_test[2]:.3f}"
        print(
            f"| {name} | {sum(full)}/60 | {f_part} | {len(out['bare'])} "
            f"| {c['valid_gold_citation']}/60 | {g_part} | {c['golden_refused']} "
            f"| {c['unanswerable_refused']}/10 "
            f"| {c['faithfulness']} | {c['helpfulness']} | {v} |"
        )
        summary[name] = out
    # outside the verdict (rule 2): the re-run default against the recorded one
    recorded = json.loads(RECORDED.read_text(encoding="utf-8"))["questions"]
    summary["reproducibility"] = {
        "same_context": sum(recorded[i]["context"] == r["context"] for i, r in base_rows.items()),
        "same_answer": sum(recorded[i]["answer"] == r["answer"] for i, r in base_rows.items()),
        "of": len(base_rows),
        "recorded_valid_gold_citation": sum(
            generate.valid_gold_citation(recorded[i]) for i in golden
        ),
    }
    print(json.dumps(summary["reproducibility"]))
    body = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (OUT / "summary.json").write_text(body, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
