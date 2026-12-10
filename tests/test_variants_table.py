from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))  # the script imports generation_table beside it
spec = importlib.util.spec_from_file_location("variants_table", SCRIPTS / "variants_table.py")
assert spec is not None
assert spec.loader is not None
table = importlib.util.module_from_spec(spec)
spec.loader.exec_module(table)


def test_the_pre_registered_verdicts() -> None:
    assert table.verdict(12, 2, 0.013, 10, 4.7) == "better"
    assert table.verdict(2, 12, 0.013, 10, 4.7) == "worse"
    assert table.verdict(5, 4, 1.0, 10, 4.7) == "no detectable difference"
    assert table.verdict(5, 4, 0.05, 9, 4.5) == "no detectable difference"  # p must be < 0.05
    # a floor fails the variant whatever the test says
    assert table.verdict(12, 2, 0.013, 8, 4.7).startswith("fails a floor: refuses 8 of 10")
    assert "faithfulness 4.49" in table.verdict(12, 2, 0.013, 10, 4.49)
    assert "faithfulness None" in table.verdict(12, 2, 0.013, 10, None)


def test_the_committed_summary_is_what_the_script_makes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # every number in summary.json (and so the README's table) comes from the two reports
    committed = table.OUT / "summary.json"
    for name in table.VARIANTS:
        shutil.copy(table.OUT / f"{name}.json", tmp_path / f"{name}.json")
    monkeypatch.setattr(table, "OUT", tmp_path)
    table.main()
    made = (tmp_path / "summary.json").read_text(encoding="utf-8")
    assert made == committed.read_text(encoding="utf-8")
