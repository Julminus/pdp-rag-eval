from __future__ import annotations

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "generation_table", Path(__file__).parent.parent / "scripts" / "generation_table.py"
)
assert spec is not None
assert spec.loader is not None
table = importlib.util.module_from_spec(spec)
spec.loader.exec_module(table)


def test_mcnemar_exact_two_sided() -> None:
    assert table.mcnemar([True] * 5, [True] * 5) == (0, 0, 1.0)
    x, y, p = table.mcnemar([True] * 19 + [False] * 2, [False] * 19 + [True] * 2)
    assert (x, y) == (19, 2)
    assert round(p, 4) == 0.0002
    assert table.mcnemar([True] * 5 + [False] * 4, [False] * 5 + [True] * 4)[2] == 1.0


def test_correct_needs_an_answer_valid_citations_and_a_gold_one() -> None:
    good = {"answerable": True, "answer": "x", "refused": False, "valid": True, "gold_cited": True}
    assert table.correct(good)
    assert not table.correct({**good, "refused": True})
    assert not table.correct({**good, "valid": False})
    assert not table.correct({**good, "gold_cited": False})
    assert not table.correct({**good, "answer": None})
    assert not table.correct({**good, "answerable": False})
