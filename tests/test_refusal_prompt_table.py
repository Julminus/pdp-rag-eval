from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))  # the script imports the other tables
spec = importlib.util.spec_from_file_location(
    "refusal_prompt_table", SCRIPTS / "refusal_prompt_table.py"
)
assert spec is not None
assert spec.loader is not None
table = importlib.util.module_from_spec(spec)
spec.loader.exec_module(table)

SAME = (2, 2, 1.0)


def test_verdicts_in_the_registered_order() -> None:
    # the primary is (refused only under calibrate, only under control, p): fewer is better
    assert table.verdict((0, 6, 0.031), SAME, 0, []) == "better"
    assert table.verdict((6, 0, 0.031), SAME, 0, []) == "worse"
    assert table.verdict((0, 5, 0.0625), SAME, 0, []) == "no detectable difference"
    assert table.verdict((0, 6, 0.031), SAME, 2, []) == "better"  # under the limit
    assert table.verdict((0, 6, 0.031), SAME, 3, []) == "answers without the gold clause"
    assert table.verdict((0, 6, 0.031), (0, 6, 0.031), 3, []) == "worse on citations"
    assert table.verdict((0, 6, 0.031), (6, 0, 0.031), 0, []) == "better"  # gains: fine
    floor = table.verdict((0, 6, 0.031), (0, 6, 0.031), 3, ["heldout: refuses 8 of 10 (floor 9)"])
    assert floor == "fails a floor: heldout: refuses 8 of 10 (floor 9)"  # floors first


def test_the_script_reads_three_identical_arms_as_no_difference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # S24k's default runs (this setup) as all three arms: nothing differs, nothing moves
    for s in table.SETS:
        (tmp_path / s).mkdir()
        report = json.loads((table.S24K / s / "default.json").read_text(encoding="utf-8"))
        for r in table.RUNS:
            arm = {**report, **({} if r == "default" else {"variants": [r]})}
            (tmp_path / s / f"{r}.json").write_text(json.dumps(arm), encoding="utf-8")
    monkeypatch.setattr(table, "OUT", tmp_path)
    table.main()
    made = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert made["verdict"] == "no detectable difference"
    assert made["primary"]["refused"] == dict.fromkeys(table.RUNS, 6)  # known before S24l
    assert (made["primary"]["only_first"], made["primary"]["only_second"]) == (0, 0)
    assert made["guard_no_gold_clause"]["answered"] == dict.fromkeys(table.RUNS, 5)
    assert made["golden"]["default"]["against_s24k"]["same_answer"] == 70
    assert made["heldout"]["control-sentence"]["answers_changed_from_default"]["n"] == 0
    assert made["reported"]["answered_only_under_calibrate"] == []


def test_the_committed_summary_is_what_the_script_makes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # every number in summary.json (and so the README's section) comes from the six reports
    committed = table.OUT / "summary.json"
    for s in table.SETS:
        (tmp_path / s).mkdir()
        for r in table.RUNS:
            shutil.copy(table.OUT / s / f"{r}.json", tmp_path / s / f"{r}.json")
    monkeypatch.setattr(table, "OUT", tmp_path)
    table.main()
    made = (tmp_path / "summary.json").read_text(encoding="utf-8")
    assert made == committed.read_text(encoding="utf-8")


def test_a_whole_reply_refusal_is_only_the_line() -> None:
    assert table.whole_refusal({"answer": "Not found in the PDP Law."})
    assert table.whole_refusal({"answer": "[Tidak ditemukan dalam UU PDP.]"})
    assert not table.whole_refusal({"answer": "X [Pasal 5]. Tidak ditemukan dalam UU PDP."})
    assert not table.whole_refusal({"answer": None})
