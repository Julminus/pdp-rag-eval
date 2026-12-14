from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))  # the script imports generation_table
spec = importlib.util.spec_from_file_location(
    "definition_citations", SCRIPTS / "definition_citations.py"
)
assert spec is not None
assert spec.loader is not None
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


def test_context_labels_back_as_hits() -> None:
    h = script.hit("Pasal 20 ayat 2")
    assert (h.citation, h.pasals, h.ayat) == ("Pasal 20 ayat 2", (20,), 2)
    h = script.hit("Pasal 4-12")
    assert (h.pasals, h.ayat) == (tuple(range(4, 13)), None)
    assert script.hit("Pasal 7").pasals == (7,)
    with pytest.raises(ValueError, match="not a context label"):
        script.hit("Pasal 7 huruf a")


def test_the_saved_runs_rescore_as_recorded_and_as_committed(tmp_path: Path) -> None:
    """main() raises if the check with the rule off differs from any recorded row; with
    the rule on it must give the committed results file."""
    assert len(script.runs()) == 26
    script.OUT = tmp_path / "out.json"
    script.main()
    got = json.loads(script.OUT.read_text(encoding="utf-8"))
    committed = ROOT / "docs/results/definition-citations.json"
    assert got == json.loads(committed.read_text(encoding="utf-8"))


def test_s24j_rescores_as_recorded_and_as_committed(tmp_path: Path) -> None:
    """The same for S24j's [Pasal 1 ayat N] rule (scripts/definition_clauses.py)."""
    spec = importlib.util.spec_from_file_location("clauses", SCRIPTS / "definition_clauses.py")
    assert spec is not None
    assert spec.loader is not None
    clauses = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(clauses)
    clauses.OUT = tmp_path / "out.json"
    clauses.main()
    got = json.loads(clauses.OUT.read_text(encoding="utf-8"))
    committed = ROOT / "docs/results/definition-clauses.json"
    assert got == json.loads(committed.read_text(encoding="utf-8"))
