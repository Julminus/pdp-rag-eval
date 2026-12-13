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


@pytest.mark.parametrize("command", [["generate"], ["search", "x"]])
@pytest.mark.parametrize("k", ["0", "-1"])
def test_k_must_be_positive(command: list[str], k: str, capsys: pytest.CaptureFixture[str]) -> None:
    # -k -1 used to reach `dense[:-1]`, a 49-chunk context; -k 0 an empty one
    with pytest.raises(SystemExit) as exc:
        cli.main([*command, "-k", k])
    assert exc.value.code == 2
    assert "must be at least 1" in capsys.readouterr().err


@pytest.mark.parametrize("w", ["-0.1", "1.5", "nan"])
def test_bm25_weight_is_from_0_to_1(w: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["evaluate", "--bm25-weight", w])
    assert exc.value.code == 2
    assert "must be from 0 to 1" in capsys.readouterr().err


def test_search_with_nothing_indexed_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # an unknown or never-ingested strategy used to print nothing and exit 0
    monkeypatch.setattr(cli.store, "search", lambda *a, **kw: [])
    assert cli.main(["search", "x", "--strategy", "fixed-128", "--embedder", "fake-hash"]) == 1
    assert "no fixed-128 chunks indexed" in capsys.readouterr().err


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
    assert report["bm25_weight"] == 1.0  # the default: the hybrid as measured so far
    row = report["results"]["structural/bm25"]
    assert set(row) >= {"overall", "lang=id", "lang=en", "questions"}
    assert len(row["questions"]) == 60
    per_question = [r["hit@3"] for r in row["questions"].values()]
    assert row["overall"]["hit@3"] == round(sum(per_question) / 60, 4)  # the summary is their mean
    assert all(len(r["top5"]) <= 5 for r in row["questions"].values())
    assert (
        0 < report["chance"]["structural"]["hit@3"] < report["chance"]["structural"]["hit@10"] < 1
    )
    # --bm25-weight reaches the retriever: at 0 the hybrid ranks as dense, at 1 it doesn't
    tops = {}
    for w in ("0", "1"):
        argv = [*args[:5], "hybrid", "--bm25-weight", w, "--out", str(out), *common]
        assert cli.main(argv) == 0
        report = json.loads(out.read_text(encoding="utf-8"))
        assert report["bm25_weight"] == float(w)
        r = report["results"]
        tops[w] = {q: v["top5"] for q, v in r["structural/hybrid"]["questions"].items()}
        dense = {q: v["top5"] for q, v in r["structural/dense"]["questions"].items()}
    assert tops["0"] == dense
    assert tops["1"] != dense
