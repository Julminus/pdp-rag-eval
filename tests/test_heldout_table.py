from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

from pdp_rag_eval import evaluate, law

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))  # the script imports the other tables
spec = importlib.util.spec_from_file_location("heldout_table", SCRIPTS / "heldout_table.py")
assert spec is not None
assert spec.loader is not None
table = importlib.util.module_from_spec(spec)
spec.loader.exec_module(table)

SAME = (3, 3, 1.0)


def test_the_heldout_set_is_new_and_valid() -> None:
    pasals = law.load(ROOT / "data/uu-27-2022.txt")
    held = evaluate.load_questions(ROOT / "data/golden/heldout.yaml", pasals)
    old = evaluate.load_questions(ROOT / "data/golden/questions.yaml", pasals)
    assert len(held) == 40
    assert sum(q.lang == "id" for q in held) == sum(q.lang == "en" for q in held) == 20
    assert not {q.id for q in held} & {q.id for q in old}
    assert not {q.question for q in held} & {q.question for q in old}
    for q in held:  # the question never names its article
        assert not any(f"pasal {a}" in q.question.lower() for a in q.articles), q.id
    # it covers articles the 60 never use
    unused = {p.number for p in pasals} - {a for q in old for a in q.articles}
    assert len(unused & {a for q in held for a in q.articles}) >= 15


def test_comparison_a_verdicts() -> None:
    assert table.verdict_a((7, 0, 0.016), 10, 4.7) == "better"
    assert table.verdict_a((0, 7, 0.016), 10, 4.7) == "worse"
    assert table.verdict_a((6, 1, 0.125), 10, 4.7) == "no detectable difference"
    assert table.verdict_a((6, 0, 0.05), 9, 4.5) == "no detectable difference"  # p < 0.05
    assert table.verdict_a((7, 0, 0.016), 8, 4.7).startswith("fails a floor: refuses 8")
    assert "faithfulness None" in table.verdict_a((7, 0, 0.016), 10, None)


def test_comparison_b_verdicts() -> None:
    better = (6, 0, 0.031)
    assert table.verdict_b(better, SAME, 2, 10, 4.7) == "better"
    assert table.verdict_b(better, SAME, 3, 10, 4.7) == "worse: drops brackets"
    assert table.verdict_b(better, SAME, -4, 10, 4.7) == "better"  # fewer is fine
    worse_valid = table.verdict_b(better, (0, 6, 0.031), 0, 10, 4.7)
    assert worse_valid == "worse: fewer valid gold citations"
    assert table.verdict_b(better, (6, 0, 0.031), 0, 10, 4.7) == "better"
    assert table.verdict_b((0, 6, 0.031), SAME, 0, 10, 4.7) == "worse: fewer full answers"
    assert table.verdict_b((7, 1, 0.070), SAME, 0, 10, 4.7) == "no detectable difference"
    assert table.verdict_b(better, SAME, 9, 8, 4.7).startswith("fails a floor")  # floors first
    # fewer valid gold citations is named before dropped brackets
    both = table.verdict_b(better, (0, 6, 0.031), 9, 10, 4.7)
    assert both == "worse: fewer valid gold citations"


def test_a_bracketless_answer() -> None:
    def row(answer: str | None, cited: list[str], refused: bool = False) -> dict[str, object]:
        return {"answer": answer, "cited": cited, "refused": refused}

    assert table.bracketless(row("Ya, sesuai Pasal 7 UU PDP.", []))
    assert not table.bracketless(row("Ya [Pasal 7].", ["Pasal 7"]))
    assert not table.bracketless(row("Tidak ditemukan dalam UU PDP.", [], refused=True))
    assert not table.bracketless(row(None, []))


def test_the_committed_summary_is_what_the_script_makes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # every number in summary.json (and so the README's table) comes from the three reports
    committed = table.OUT / "summary.json"
    for name in table.RUNS:
        shutil.copy(table.OUT / f"{name}.json", tmp_path / f"{name}.json")
    monkeypatch.setattr(table, "OUT", tmp_path)
    table.main()
    made = (tmp_path / "summary.json").read_text(encoding="utf-8")
    assert made == committed.read_text(encoding="utf-8")
