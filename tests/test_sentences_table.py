from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))  # the script imports generation_table and variants_table
spec = importlib.util.spec_from_file_location("sentences_table", SCRIPTS / "sentences_table.py")
assert spec is not None
assert spec.loader is not None
table = importlib.util.module_from_spec(spec)
spec.loader.exec_module(table)

SAME = (3, 3, 1.0)


def test_the_pre_registered_verdicts() -> None:
    assert table.verdict((6, 0, 0.031), SAME, 10, 4.7) == "better"
    assert table.verdict((0, 6, 0.031), SAME, 10, 4.7) == "worse: fewer full answers"
    assert table.verdict((7, 1, 0.070), SAME, 10, 4.7) == "no detectable difference"
    assert table.verdict((6, 0, 0.05), SAME, 9, 4.5) == "no detectable difference"  # p < 0.05
    # fewer valid gold citations fails it even with fuller answers; more doesn't matter
    worse = table.verdict((6, 0, 0.031), (0, 6, 0.031), 10, 4.7)
    assert worse == "worse: fewer valid gold citations"
    assert table.verdict((6, 0, 0.031), (6, 0, 0.031), 10, 4.7) == "better"
    # a floor fails the variant whatever the tests say
    assert table.verdict((6, 0, 0.031), SAME, 8, 4.7).startswith("fails a floor: refuses 8")
    assert "faithfulness 4.49" in table.verdict((6, 0, 0.031), SAME, 10, 4.49)
    assert "faithfulness None" in table.verdict((6, 0, 0.031), SAME, 10, None)


def test_a_full_answer_has_five_words_outside_its_brackets() -> None:
    def row(answer: str | None, refused: bool = False) -> dict[str, object]:
        return {"answer": answer, "refused": refused}

    assert not table.full_answer(row("[Pasal 46 ayat 3]"))
    assert not table.full_answer(row("[Terjawab berdasarkan Pasal 4 ayat 2 huruf a]"))
    assert not table.full_answer(row("Within 72 hours only [Pasal 46 ayat 1]."))  # 4 words
    assert table.full_answer(row("Within 3 x 24 hours [Pasal 46 ayat 1]."))  # 5
    assert not table.full_answer(row("Not found in the PDP Law, so no answer here.", True))
    assert not table.full_answer(row(None))
    # a bracket between two words doesn't join them
    assert table.full_answer(row("one two[x]three four five"))


def test_the_committed_summary_is_what_the_script_makes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # every number in summary.json (and so the README's table) comes from the two reports
    committed = table.OUT / "summary.json"
    for name in ("default", "sentences"):
        shutil.copy(table.OUT / f"{name}.json", tmp_path / f"{name}.json")
    monkeypatch.setattr(table, "OUT", tmp_path)
    table.main()
    made = (tmp_path / "summary.json").read_text(encoding="utf-8")
    assert made == committed.read_text(encoding="utf-8")
