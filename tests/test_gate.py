from __future__ import annotations

import gzip
import json
import shutil
from collections.abc import Sequence
from pathlib import Path

import pytest
from evalkit.prompts import Prompt
from evalkit.providers.base import Completion, GenerationParams, ProviderError
from evalkit.providers.ollama import OllamaProvider

from pdp_rag_eval import cli, gate, generate


class Stub:
    name = "bge-m3"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[0.123456, -0.5, float(len(t))] for t in texts]


def test_replay_returns_recorded_vectors_rounded_and_refuses_the_rest(tmp_path: Path) -> None:
    path = tmp_path / "e.jsonl.gz"
    assert gate.record_embeddings(["a", "bb", "a"], Stub(), path) == 2
    replay = gate.ReplayEmbedder(path)
    assert replay.embed(["bb", "a"]) == [[0.1235, -0.5, 2.0], [0.1235, -0.5, 1.0]]
    with pytest.raises(ValueError, match=r"1 text\(s\) weren't recorded.*gate --record"):
        replay.embed(["a", "new"])


def test_a_recording_is_byte_identical_when_nothing_changed(tmp_path: Path) -> None:
    a, b = tmp_path / "a.gz", tmp_path / "b.gz"
    gate.record_embeddings(["x", "y"], Stub(), a)
    gate.record_embeddings(["x", "y"], Stub(), b)
    assert a.read_bytes() == b.read_bytes()
    assert json.loads(gzip.decompress(a.read_bytes()).splitlines()[0])["vector"][0] == 0.1235


def test_only_bge_m3_can_be_recorded(tmp_path: Path) -> None:
    other = Stub()
    other.name = "fake-hash"
    with pytest.raises(ValueError, match="replays bge-m3, not fake-hash"):
        gate.record_embeddings(["x"], other, tmp_path / "e.gz")


def test_check_lists_every_measure_below_its_floor() -> None:
    floors = {"a": 0.5, "b": 0.5, "c": 0.5}
    assert gate.check({"a": 0.5, "b": 0.4, "c": None}, floors) == ["b 0.4 < 0.5", "c None < 0.5"]


def test_the_subset_is_every_third_and_balanced(pasals: list) -> None:  # type: ignore[type-arg]
    from pdp_rag_eval import evaluate

    questions = gate.subset(evaluate.load_questions(cli.DEFAULT_GOLDEN, pasals))
    assert len(questions) == 20
    assert sum(q.lang == "id" for q in questions) == 10


class Offline(OllamaProvider):
    """Ollama's identity, so recorded replies still match, but no server behind it."""

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        raise ProviderError("ollama: no server (test)", retryable=False)


@pytest.mark.postgres
def test_the_gate_passes_from_the_recordings_without_ollama(
    empty_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        cli, "make_provider", lambda spec, **kw: Offline(spec.split(":", 1)[1], host=kw["base_url"])
    )
    assert cli.main(["gate", "--database-url", empty_db]) == 0


@pytest.mark.postgres
def test_the_gate_fails_when_a_prompt_changes(
    empty_db: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        cli, "make_provider", lambda spec, **kw: Offline(spec.split(":", 1)[1], host=kw["base_url"])
    )
    monkeypatch.setitem(generate._RULES, "en", generate._RULES["en"] + " Be nice.")
    assert cli.main(["gate", "--database-url", empty_db]) == 1
    err = capsys.readouterr().err
    assert "no recorded answer or grade for en-" in err
    assert "re-record" in err


@pytest.mark.postgres
def test_the_gate_fails_below_a_floor(
    empty_db: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(
        cli, "make_provider", lambda spec, **kw: Offline(spec.split(":", 1)[1], host=kw["base_url"])
    )
    recordings = tmp_path / "gate"
    shutil.copytree(gate.GATE, recordings)
    floors = json.loads((recordings / "floors.json").read_text(encoding="utf-8"))
    (recordings / "floors.json").write_text(
        json.dumps({**floors, "recall@5": 0.99}), encoding="utf-8"
    )
    assert cli.main(["gate", "--dir", str(recordings), "--database-url", empty_db]) == 1
    assert "recall@5 0.85 < 0.99" in capsys.readouterr().err


class Live(OllamaProvider):
    """A model that would answer anything: the replay must not ask it."""

    calls = 0

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        Live.calls += 1
        return Completion(text="[Pasal 1] x", model=self.model, finish_reason="stop")


@pytest.mark.postgres
def test_the_replay_never_calls_a_model_even_when_one_is_running(
    empty_db: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    recordings = tmp_path / "gate"
    shutil.copytree(gate.GATE, recordings)
    before = sorted(p.name for p in recordings.rglob("*"))
    monkeypatch.setattr(
        cli, "make_provider", lambda spec, **kw: Live(spec.split(":", 1)[1], host=kw["base_url"])
    )
    monkeypatch.setattr(cli, "_unload", lambda spec: None)
    monkeypatch.setitem(generate._RULES, "en", generate._RULES["en"] + " Be nice.")
    Live.calls = 0
    assert cli.main(["gate", "--dir", str(recordings), "--database-url", empty_db]) == 1
    assert Live.calls == 0
    assert sorted(p.name for p in recordings.rglob("*")) == before  # nothing written
    assert "re-record" in capsys.readouterr().err


@pytest.mark.postgres
def test_any_change_from_the_recorded_values_fails(
    empty_db: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(
        cli, "make_provider", lambda spec, **kw: Offline(spec.split(":", 1)[1], host=kw["base_url"])
    )
    recordings = tmp_path / "gate"
    shutil.copytree(gate.GATE, recordings)
    recorded = json.loads((recordings / "recorded.json").read_text(encoding="utf-8"))
    (recordings / "recorded.json").write_text(
        json.dumps({**recorded, "hit@3": 0.7}), encoding="utf-8"
    )
    assert cli.main(["gate", "--dir", str(recordings), "--database-url", empty_db]) == 1
    assert "hit@3 is 0.8, recorded 0.7 (if intended, re-record)" in capsys.readouterr().err
    (recordings / "recorded.json").unlink()
    assert cli.main(["gate", "--dir", str(recordings), "--database-url", empty_db]) == 1
    assert "no recorded values" in capsys.readouterr().err


def test_changed_lists_moves_in_both_directions() -> None:
    assert gate.changed({"a": 0.9, "b": 0.5}, {"a": 0.8, "b": 0.5}) == [
        "a is 0.9, recorded 0.8 (if intended, re-record)"
    ]


class Recorder(OllamaProvider):
    """A stand-in for the real models during --record: answers, and grades as a judge."""

    judge_fails = False

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        if prompt.system and "impartial evaluator" in prompt.system:
            if Recorder.judge_fails:
                raise ProviderError("judge down", retryable=False)
            scores = dict.fromkeys(generate.DIMENSIONS, 4)
            text = json.dumps({"rationale": "ok", "scores": scores, "failure_modes": []})
        else:
            text = "Yes, the subject has this right under the law [Pasal 1]."
        return Completion(text=text, model=self.model, finish_reason="stop")


class Vectors:
    name = "bge-m3"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return gate.ReplayEmbedder().embed(texts)


def _record(
    tmp_path: Path, empty_db: str, monkeypatch: pytest.MonkeyPatch, loose: bool = False
) -> tuple[Path, int]:
    recordings = tmp_path / "gate"
    shutil.copytree(gate.GATE, recordings)
    if loose:  # the stand-in answers badly: floors at 0 let its recording through
        floors = json.loads((recordings / "floors.json").read_text(encoding="utf-8"))
        (recordings / "floors.json").write_text(
            json.dumps(dict.fromkeys(floors, 0)), encoding="utf-8"
        )
    monkeypatch.setattr(cli.embed, "make", lambda name, cache_dir=None: Vectors())
    monkeypatch.setattr(
        cli,
        "make_provider",
        lambda spec, **kw: Recorder(spec.split(":", 1)[1], host=kw["base_url"]),
    )
    monkeypatch.setattr(cli, "_unload", lambda spec, host=None: None)
    code = cli.main(["gate", "--record", "--dir", str(recordings), "--database-url", empty_db])
    return recordings, code


@pytest.mark.postgres
def test_a_complete_recording_replaces_the_replies_and_the_recorded_values(
    empty_db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    Recorder.judge_fails = False
    recordings, code = _record(tmp_path, empty_db, monkeypatch, loose=True)
    assert code == 0
    recorded = json.loads((recordings / "recorded.json").read_text(encoding="utf-8"))
    assert recorded["faithfulness"] == 4.0  # the stand-in's grades, not the old ones
    assert len(list((recordings / "evalkit").rglob("*.json"))) == 60
    assert not (recordings / "evalkit" / "evalkit").exists()
    assert not list(tmp_path.glob(".gate-staging-*"))
    # and the new recording replays
    monkeypatch.setattr(
        cli, "make_provider", lambda spec, **kw: Offline(spec.split(":", 1)[1], host=kw["base_url"])
    )
    assert cli.main(["gate", "--dir", str(recordings), "--database-url", empty_db]) == 0


@pytest.mark.postgres
def test_an_incomplete_recording_leaves_everything_as_it_was(
    empty_db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    Recorder.judge_fails = True
    before = {p.name: p.read_bytes() for p in gate.GATE.rglob("*") if p.is_file()}
    recordings, code = _record(tmp_path, empty_db, monkeypatch)
    Recorder.judge_fails = False
    assert code == 1
    after = {p.name: p.read_bytes() for p in recordings.rglob("*") if p.is_file()}
    assert after == before
    assert not list(tmp_path.glob(".gate-staging-*"))


@pytest.mark.postgres
def test_a_recording_below_a_floor_leaves_everything_as_it_was(
    empty_db: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    Recorder.judge_fails = False
    before = {p.name: p.read_bytes() for p in gate.GATE.rglob("*") if p.is_file()}
    recordings, code = _record(tmp_path, empty_db, monkeypatch)  # the real floors
    assert code == 1
    assert "faithfulness 4.0 < 4.38" in capsys.readouterr().err
    assert {p.name: p.read_bytes() for p in recordings.rglob("*") if p.is_file()} == before
