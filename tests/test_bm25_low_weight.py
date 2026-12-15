from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))  # the script imports bm25_weight and generation_table
spec = importlib.util.spec_from_file_location("bm25_low_weight", SCRIPTS / "bm25_low_weight.py")
assert spec is not None
assert spec.loader is not None
lw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lw)

IDS = [f"ho-{c}-{i:02d}" for c in ("en", "id") for i in range(1, 21)]


def rows(hits: set[str]) -> dict[str, dict[str, object]]:
    return {q: {"hit@3": float(q in hits), "hit@5": 1.0, "mrr": 0.5, "top5": []} for q in IDS}


def test_choose_on_the_finer_grid_takes_the_lower_of_a_tie() -> None:
    by_weight = {w: rows(set()) for w in lw.GRID}
    by_weight[0.05] = by_weight[0.02] = rows({"ho-id-01"})
    assert lw.choose(by_weight, IDS) == 0.02


def test_confirm_decides_by_the_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    dense = rows(set())
    hybrid = {w: rows(set()) for w in lw.GRID}
    hybrid[0.1] = rows({f"ho-id-{i:02d}" for i in range(1, 10)})  # 9 to 0: p = 0.0039
    monkeypatch.setattr(lw, "runs", lambda *_: (dict.fromkeys(lw.GRID, dense), hybrid))
    plain = {"weight": 0.0, "weight_id": 0.0}
    selection = {s + t: plain for s in lw.STRATEGIES for t in lw.SETTINGS}
    selection["fixed-512"] = {"weight": 0.1, "weight_id": 0.1}
    out = lw.confirm(selection)
    tests = out["fixed-512"]["tests"]
    assert tests["primary"]["vs_dense"] == {"only_this": 9, "only_other": 0, "p": 0.0039}
    assert tests["indonesian"]["questions"] == 20
    assert tests["indonesian"]["hit@3"] == 9
    assert tests["primary"]["justifies_answer_test"]
    assert out["structural"]["tests"]["primary"]["vs_dense"] is None  # 0 is dense
    assert out["decision"] == "answer-level test justified"
    hybrid[0.1] = rows({f"ho-id-{i:02d}" for i in range(1, 9)})  # 8 to 0: p = 0.0078 > 0.00625
    assert lw.confirm(selection)["decision"] == "no answer-level test"
    hybrid[0.0] = rows({"ho-en-01"})  # w = 0 must rank as dense
    with pytest.raises(AssertionError):
        lw.confirm(selection)


def test_check_names_a_question_that_doesnt_reproduce(monkeypatch: pytest.MonkeyPatch) -> None:
    saved = rows({"ho-en-01"})
    monkeypatch.setattr(lw, "cell", lambda *_: saved)
    same = dict.fromkeys(lw.GRID, saved)
    assert lw.check("fixed-512", "", same, same) == []
    moved = dict(same)
    moved[1.0] = {**saved, "ho-en-01": {**saved["ho-en-01"], "top5": ["Pasal 1-4"]}}
    assert lw.check("fixed-512", "+rerank", same, moved) == [
        "fixed-512+rerank w1 ho-en-01: ['Pasal 1-4'] != []"
    ]
    # clauses are checked against S24h at 0.25 and up, not against the matrix's hybrid
    assert lw.check("structural", "", same, moved) == [
        "structural hybrid w1 vs S24h ho-en-01: ['Pasal 1-4'] != []"
    ]


def test_select_chooses_per_language_and_stops_on_a_failed_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saved = rows(set())
    hybrid = dict.fromkeys(lw.GRID, saved)
    hybrid[0.5] = rows({"ho-en-01", "ho-en-02"})  # best overall
    hybrid[0.2] = rows({"ho-id-01"})  # best among the Indonesian questions
    monkeypatch.setattr(lw, "check", lambda *_: [])
    monkeypatch.setattr(lw, "runs", lambda *_: (dict.fromkeys(lw.GRID, saved), hybrid))
    out = lw.select()["fixed-512"]
    assert (out["weight"], out["weight_id"]) == (0.5, 0.2)
    assert out["hit@3_by_weight"]["0.5"] == {"all": 2, "en": 2, "id": 0}
    monkeypatch.setattr(lw, "check", lambda *_: ["a row moved"])
    with pytest.raises(SystemExit, match="a row moved"):
        lw.select()


def test_the_committed_choice_and_summary_are_what_the_script_makes() -> None:
    # every number in S24m's files (and so the README's section) comes from the 20 saved runs
    selection = (lw.OUT / "selection.json").read_text(encoding="utf-8")
    assert json.dumps(lw.select(), indent=1) + "\n" == selection
    made = json.dumps(lw.confirm(json.loads(selection)), indent=1) + "\n"
    assert made == (lw.OUT / "summary.json").read_text(encoding="utf-8")
