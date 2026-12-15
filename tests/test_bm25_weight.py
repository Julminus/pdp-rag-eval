from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))  # the script imports generation_table
spec = importlib.util.spec_from_file_location("bm25_weight", SCRIPTS / "bm25_weight.py")
assert spec is not None
assert spec.loader is not None
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)

IDS = [f"{c}-{i:02d}" for c in ("en", "id") for i in range(1, 11)]


def rows(hits: set[str]) -> dict[str, dict[str, float]]:
    one = {"hit@5": 1.0, "mrr": 0.5, "clause_hit@3": 0.0}
    return {q: {"hit@3": float(q in hits), **one} for q in IDS}


def test_lang() -> None:
    assert [bw.lang(q) for q in ("id-01", "en-30", "ho-id-01", "ho-en-20")] == [
        "id",
        "en",
        "id",
        "en",
    ]
    with pytest.raises(AssertionError):
        bw.lang("xx-01")


def test_choose_takes_the_best_and_a_tie_goes_to_the_lower_weight() -> None:
    en = {q for q in IDS if q.startswith("en")}
    by_weight = {w: rows(set()) for w in bw.GRID}
    by_weight[0.5] = rows({"id-01", "id-02"})
    by_weight[0.75] = rows({"id-01", "id-02"})  # tied with 0.5
    by_weight[0.0] = rows(en)
    assert bw.choose(by_weight, IDS) == 0.0  # 10 hits beat 2
    assert bw.choose(by_weight, [q for q in IDS if q.startswith("id")]) == 0.5
    assert bw.choose({w: rows(set()) for w in bw.GRID}, IDS) == 0.0  # all tied


def test_combine_takes_each_question_from_its_languages_weight() -> None:
    by_weight = {w: rows(set()) for w in bw.GRID}
    by_weight[0.0] = rows({"en-01", "id-01"})
    by_weight[1.0] = rows({"id-02"})
    got = bw.combine(by_weight, {"en": 0.0, "id": 1.0})
    assert {q for q, r in got.items() if r["hit@3"]} == {"en-01", "id-02"}


def test_confirm_decides_by_the_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    dense = rows(set())
    wins = rows(set(IDS[:8]))  # 8 to 0 over dense: p = 0.0078 < 0.0125
    by_weight = {w: rows(set()) for w in bw.GRID}
    by_weight[0.25] = wins
    monkeypatch.setattr(bw, "runs", lambda prefix, setting: (dense, by_weight))
    chosen = {"weight": 0.25, "per_language": {"en": 0.0, "id": 0.0}}
    out = bw.confirm({"plain": chosen, "+rerank": chosen})
    weight = out["plain"]["chosen"]["weight"]
    assert weight["vs_dense"] == {"only_this": 8, "only_other": 0, "p": 0.0078}
    assert weight["justifies_answer_test"]
    assert out["plain"]["chosen"]["per_language"]["vs_dense"] is None  # all 0 is dense
    assert out["decision"] == "answer-level test justified"
    by_weight[0.25] = rows(set(IDS[:7]))  # 7 to 0: p = 0.0156, not enough
    out = bw.confirm({"plain": chosen, "+rerank": chosen})
    assert out["decision"] == "no answer-level test"
    assert out["plain"]["chosen"]["weight"]["vs_plain_hybrid"]["only_this"] == 7


def test_the_committed_choice_and_summary_are_what_the_script_makes() -> None:
    # S24h's numbers (and the README's) come from its saved runs; S24m generalised the
    # functions this uses, and this keeps them reproducing S24h's files byte for byte
    selection = (bw.OUT / "selection.json").read_text(encoding="utf-8")
    assert json.dumps(bw.select(), indent=1) + "\n" == selection
    made = json.dumps(bw.confirm(json.loads(selection)), indent=1) + "\n"
    assert made == (bw.OUT / "summary.json").read_text(encoding="utf-8")
