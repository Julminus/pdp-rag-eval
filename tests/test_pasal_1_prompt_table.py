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
spec = importlib.util.spec_from_file_location(
    "pasal_1_prompt_table", SCRIPTS / "pasal_1_prompt_table.py"
)
assert spec is not None
assert spec.loader is not None
table = importlib.util.module_from_spec(spec)
spec.loader.exec_module(table)

SAME = (2, 2, 1.0)


def test_the_registered_questions_are_those_whose_gold_is_pasal_1() -> None:
    pasals = law.load(ROOT / "data/uu-27-2022.txt")
    ids = [
        q.id
        for name in ("questions", "heldout")
        for q in evaluate.load_questions(ROOT / f"data/golden/{name}.yaml", pasals)
        if 1 in q.articles
    ]
    assert tuple(ids) == table.PASAL_1


def test_verdicts_in_the_registered_order() -> None:
    assert table.verdict((6, 0, 0.031), SAME, []) == "better"
    assert table.verdict((0, 6, 0.031), SAME, []) == "worse"
    assert table.verdict((5, 0, 0.0625), SAME, []) == "no detectable difference"
    assert table.verdict((6, 0, 0.031), (0, 6, 0.031), []) == "worse elsewhere"
    assert table.verdict((6, 0, 0.031), (6, 0, 0.031), []) == "better"  # gains elsewhere: fine
    floor = table.verdict((6, 0, 0.031), (0, 6, 0.031), ["heldout: refuses 8 of 10 (floor 9)"])
    assert floor == "fails a floor: heldout: refuses 8 of 10 (floor 9)"  # floors first


def test_forms_counts_definition_numbers_and_bare_pasal_1() -> None:
    rows = {
        "a": {"answer": "[Pasal 1 ayat 7]", "cited": ["Pasal 1 ayat 7"]},
        "b": {"answer": "[Pasal 1] [Pasal 19]", "cited": ["Pasal 1", "Pasal 19"]},
        "c": {"answer": "[Pasal 10] [Pasal 11 ayat 1]", "cited": ["Pasal 10", "Pasal 11 ayat 1"]},
        "e": {"answer": "[Pasal 1 nomor 5]", "cited": ["Pasal 1"]},
        "d": {"answer": None},
    }
    assert table.forms(rows) == {
        "pasal_1_ayat": ["a"],
        "pasal_1_exact": ["b"],
        "pasal_1_read": ["b", "e"],
    }


def test_the_committed_summary_is_what_the_script_makes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # every number in summary.json (and so the README's section) comes from the four reports
    committed = table.OUT / "summary.json"
    for s in table.SETS:
        (tmp_path / s).mkdir()
        for r in table.RUNS:
            shutil.copy(table.OUT / s / f"{r}.json", tmp_path / s / f"{r}.json")
    monkeypatch.setattr(table, "OUT", tmp_path)
    table.main()
    made = (tmp_path / "summary.json").read_text(encoding="utf-8")
    assert made == committed.read_text(encoding="utf-8")
