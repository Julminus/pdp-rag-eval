from __future__ import annotations

import json
from pathlib import Path

import pytest

from pdp_rag_eval import cli, source

from .conftest import TEXT


def test_fetch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(source, "save", lambda path: 7)
    assert cli.main(["fetch", "--out", str(tmp_path / "x.txt")]) == 0
    assert "revision 7" in capsys.readouterr().out


@pytest.mark.postgres
def test_ingest_and_search(
    empty_db: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    common = ["--embedder", "fake-hash", "--database-url", empty_db]
    assert cli.main(["ingest", "--text", str(TEXT), "--cache", str(tmp_path), *common]) == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [(r["strategy"], r["chunks"]) for r in lines] == [
        ("structural", 156),
        ("fixed-256", 24),
        ("fixed-512", 11),
    ]
    assert (
        cli.main(["search", "notifikasi kegagalan pelindungan data pribadi", "-k", "2", *common])
        == 0
    )
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 2
    assert " Pasal " in out[0]
    assert "UU PDP" not in out[0]  # the clause's text, not the chunk's header line


def test_errors_exit_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        cli.main(["ingest", "--text", str(tmp_path / "missing.txt"), "--embedder", "fake-hash"])
        == 1
    )
    assert "error:" in capsys.readouterr().err
    url = "postgresql://nobody:x@127.0.0.1:1/none?connect_timeout=2"
    assert cli.main(["search", "x", "--embedder", "fake-hash", "--database-url", url]) == 1
    assert "is Postgres up?" in capsys.readouterr().err


@pytest.mark.postgres
def test_evaluate(empty_db: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    common = ["--embedder", "fake-hash", "--database-url", empty_db]
    assert cli.main(["ingest", "--text", str(TEXT), "--strategies", "structural", *common]) == 0
    out = tmp_path / "r.json"
    args = [
        "evaluate",
        "--strategies",
        "structural",
        "--retrievers",
        "dense",
        "bm25",
        "--out",
        str(out),
    ]
    assert cli.main([*args, *common]) == 0
    printed = capsys.readouterr().out
    assert "structural/bm25" in printed
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["questions"] == 60
    row = report["results"]["structural/bm25"]
    assert set(row) >= {"overall", "lang=id", "lang=en", "questions"}
    assert len(row["questions"]) == 60
    per_question = [r["hit@3"] for r in row["questions"].values()]
    assert row["overall"]["hit@3"] == round(sum(per_question) / 60, 4)  # the summary is their mean
    assert all(len(r["top5"]) <= 5 for r in row["questions"].values())
    assert (
        0 < report["chance"]["structural"]["hit@3"] < report["chance"]["structural"]["hit@10"] < 1
    )
