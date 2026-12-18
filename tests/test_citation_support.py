from __future__ import annotations

import asyncio
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, ClassVar

import pytest
from evalkit.prompts import Prompt
from evalkit.providers.base import Completion, GenerationParams, Provider

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("citation_support", SCRIPTS / "citation_support.py")
assert spec is not None
assert spec.loader is not None
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)


def test_plan_gives_the_registered_counts_and_prompt_hash() -> None:
    # the numbers docs/prereg-s24o-citation-support.md registers; any change is an amendment
    assert cs.plan(list(cs.answers())) == {
        "distinct answers": 262,
        "refusals (not checked)": 30,
        "answers without a bracketed citation": 14,
        "citations": 261,
        "citations of a clause the law doesn't have (no request)": 9,
        "range citations": 0,  # support.citing's shortcut doesn't arise
        "known wrong answers found": "24 of 24",
        "catch set": 15,
        "known wrong citations not found in their answer": [],
        "fully correct answers": 172,
        "fully correct, distinct questions": 75,
        "every citation valid, no gold article cited": ["id-11", "id-11"],  # S21's, S22's
        "prompts sha256": cs.PROMPTS_SHA256,
    }
    tiers = [t for *_, t in cs.CATCH]
    assert [tiers.count(t) for t in ("sentence", "question", "other")] == [6, 9, 9]


def test_fully_correct_needs_every_recorded_check() -> None:
    row = {
        "answerable": True,
        "refused": False,
        "cited": ["Pasal 5"],
        "valid": True,
        "grounded": True,
        "gold_cited": True,
        "citation_precision": 1.0,
    }
    assert cs.fully_correct(row)
    for change in (
        {"answerable": False},
        {"refused": True},
        {"cited": []},
        {"valid": False},
        {"grounded": False},
        {"gold_cited": False},
        {"citation_precision": 0.5},
    ):
        assert not cs.fully_correct(row | change), change


def item(**kw: Any) -> dict[str, Any]:
    base = {
        "id": "x",
        "lang": "en",
        "answer": "It holds [Pasal 5].",
        "files": ["f.json"],
        "fully_correct": False,
        "valid": True,
        "gold_cited": True,
        "wrong_citations": [],
        "catch": None,
        "flag": "supported",
        "citations": [],
    }
    return base | kw


def cite(name: str, verdict: str, by: str = "judge") -> dict[str, Any]:
    return {"cite": name, "verdict": verdict, "reason": "r", "by": by, "reasks": 0}


def test_a_catch_is_a_registered_citation_judged_not_supported() -> None:
    wrong = item(catch="question", wrong_citations=["Pasal 56 ayat 1", "Pasal 55 ayat 1"])
    assert cs.caught(wrong | {"citations": [cite("Pasal 55 ayat 1", "not_supported")]})
    assert not cs.caught(wrong | {"citations": [cite("Pasal 13", "not_supported")]})
    assert not cs.caught(wrong | {"citations": [cite("Pasal 55 ayat 1", "unclear")]})
    assert cs.caught(wrong | {"citations": [cite("Pasal 55 ayat 1", "unclear")]}, unclear=True)


def test_verdicts_in_the_registered_order() -> None:
    assert cs.verdict(15, 17, 172, 0.0, False) == "fit as a screen"  # 17 / 172 = 0.099
    assert cs.verdict(11, 18, 172, 0.0, False) == "catches, but flags too many correct answers"
    assert cs.verdict(10, 0, 172, 0.0, False) == "partial"
    assert cs.verdict(8, 0, 172, 0.0, False) == "partial"
    assert cs.verdict(7, 0, 172, 0.0, False) == "misses"
    assert cs.verdict(15, 0, 172, 0.051, False) == "uninterpretable"
    assert cs.verdict(15, 0, 172, 0.05, True) == "uninterpretable"
    assert cs.verdict(11, 0, 172, 0.05, False) == "fit as a screen"


def test_summary_counts_catches_flags_and_errors() -> None:
    items = [
        item(
            id="c1",
            catch="sentence",
            wrong_citations=["Pasal 33"],
            flag="not_supported",
            citations=[cite("Pasal 33", "not_supported")],
        ),
        item(
            id="c2",
            catch="question",
            wrong_citations=["Pasal 13 ayat 2"],
            flag="unclear",
            citations=[cite("Pasal 13 ayat 2", "unclear")],
        ),
        item(
            id="o1",
            catch="other",
            wrong_citations=["Pasal 1"],
            citations=[cite("Pasal 1", "supported")],
        ),
        item(
            id="ok",
            lang="id",
            fully_correct=True,
            flag="not_supported",
            citations=[cite("Pasal 5", "not_supported"), cite("Pasal 6", "error")],
        ),
        item(
            id="ok",
            fully_correct=True,
            flag="error",
            citations=[cite("Pasal 7", "unclear"), cite("Pasal 8", "error")],
        ),
        item(id="ok2", fully_correct=True, citations=[cite("Pasal 7", "supported")]),
        item(
            id="bad",
            answer="It holds [Pasal 23 ayat 1].",
            gold_cited=False,
            flag="not_supported",
            citations=[cite("Pasal 23 ayat 1", "not_supported", by="check")],
        ),
        item(id="no", flag="refused"),
    ]
    out = cs.summarize(items, 7000)
    assert out["primary"] == {
        "caught": "1 of 2",
        "fully correct answers flagged not supported": "1 of 3",
        "flag rate": 0.333,
    }
    assert out["verdict"] == "uninterpretable"  # 2 errors in 8 judged citations
    second = out["secondary"]
    assert second["caught by tier"] == {"sentence": "1 of 1", "question": "0 of 1"}
    assert second["caught, unclear counted"] == 2
    assert second["other known wrong answers caught"] == "0 of 1"
    assert second["fully correct flagged, unclear counted"] == 2  # an error doesn't hide one
    assert second["fully correct flagged, distinct questions"] == "1 of 2"
    assert second["flags, every citation valid but no gold article cited"] == {"not_supported": 1}
    assert second["not supported by the check (no such clause)"] == 1
    assert second["citation verdicts by language"]["id"] == {"not_supported": 1, "error": 1}
    assert second["fully correct answers flagged (for a reading against the law)"] == [
        {"id": "ok", "file": "f.json", "flagged": [("Pasal 5", "r")]}
    ]
    assert out["run"]["judge requests (citations)"] == 8
    assert out["run"]["errors"] == 2
    assert not out["run"]["a request could pass the context"]
    assert cs.summarize(items, 7681)["run"]["a request could pass the context"]


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


def test_final_means_finished_and_not_voided() -> None:
    assert not cs.final([])
    assert not cs.final(["started at a on b"])  # a crash: a new attempt may start
    assert cs.final(["started at a on b", "finished: answers.json written"])
    assert cs.final(["finished: x", "watchdog: none"])
    assert not cs.final(["finished: x", "watchdog: void: unloaded"])
    # only the line right after `finished` decides: a void after "none" changes nothing
    assert cs.final(["finished: x", "watchdog: none", "watchdog: void: later"])
    assert not cs.unexplained_crash([])
    assert cs.unexplained_crash(["started at a on b"])
    assert not cs.unexplained_crash(["started at a on b", "crash: the server stopped"])
    assert not cs.unexplained_crash(["started at a on b", "finished: x"])
    assert cs.unexplained_crash(["started at a on b", "crash: x", "started at c on b"])
    assert cs.final(["finished: x", "watchdog: void: y", "started at c on b", "finished: z"])
    assert cs.log_lines("2026-12-17T01:00:00+00:00 started at a on b\n") == ["started at a on b"]
    assert cs.build({"version": {"version": "0.40"}, "judge digest": "d"}) == "ollama 0.40 judge d"


def test_run_refuses_unless_everything_is_committed_pushed_and_as_registered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "repo").mkdir()
    repo = (tmp_path / "repo").resolve()
    monkeypatch.setattr(cs, "ROOT", repo)
    monkeypatch.setattr(cs, "PREREG", repo / "docs/prereg.md")
    monkeypatch.setattr(cs, "RESULTS", repo / "docs")
    monkeypatch.setattr(cs, "FILES", ("a.json",))
    monkeypatch.setattr(cs, "INPUTS", ("run.py",))
    monkeypatch.setattr(cs, "CACHE", repo / "cache")
    monkeypatch.setattr(cs, "OUT", repo / "docs/out")
    monkeypatch.setattr(cs, "commit_gib", lambda: 20.0)
    monkeypatch.setattr(cs, "prompts_sha256", lambda items: "h")
    monkeypatch.setattr(cs, "PROMPTS_SHA256", "h")
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "origin.git")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "t")
    git(repo, "config", "user.email", "t@example.com")
    git(repo, "remote", "add", "origin", str(tmp_path / "origin.git"))
    for name in ("docs/prereg.md", "docs/a.json", "run.py"):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("x", encoding="utf-8")
    assert cs.refusals([], "b1") == [
        "docs/prereg.md is not committed unchanged",
        "run.py is not committed unchanged",
        "docs/a.json is not committed unchanged",
        "could not fetch origin/main",  # an empty remote
    ]

    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "register")
    git(repo, "push", "-q", "origin", "main")
    assert cs.refusals([], "b1") == []

    (repo / "run.py").write_text("y", encoding="utf-8")
    git(repo, "commit", "-q", "-am", "committed, not pushed")
    assert cs.refusals([], "b1") == ["HEAD is not on origin/main: push it first"]
    git(repo, "push", "-q", "origin", "main")

    # an attempt: its start line is published by `run` itself, before any request
    monkeypatch.setattr(cs, "now", lambda: "t")
    head = cs.git("rev-parse", "HEAD").stdout.strip()
    cs.attempt(f"started at {head} on b1")
    cs.publish("data: attempt", cs.OUT / cs.LOG)
    (repo / "cache").mkdir()
    (repo / "cache/entry").write_text("{}", encoding="utf-8")
    assert cs.refusals([], "b2") == [
        "the last attempt didn't finish: push a `<time> crash: <cause>` line first",
        "the server is b2, not the first attempt's",
        "cache is not empty: delete it (a new attempt starts empty)",
    ]
    (repo / "cache/entry").unlink()
    # a crashed attempt: a new one may start once the crash is explained on GitHub
    assert cs.refusals([], "b1") == [
        "the last attempt didn't finish: push a `<time> crash: <cause>` line first"
    ]
    cs.attempt("crash: the server stopped")
    cs.publish("data: crash", cs.OUT / cs.LOG)
    assert cs.refusals([], "b1") == []
    cs.attempt(f"started at {head} on b1")
    cs.publish("data: attempt 2", cs.OUT / cs.LOG)

    cs.attempt("finished: answers.json written")
    (repo / "docs/out/answers.json").write_text("{}", encoding="utf-8")
    assert cs.refusals([], "b1") == [  # not pushed yet: GitHub still shows a crash
        "docs/out has changes that aren't committed",
        "the last attempt didn't finish: push a `<time> crash: <cause>` line first",
    ]
    cs.publish("data: answers", cs.OUT / "answers.json", cs.OUT / cs.LOG)
    assert cs.refusals([], "b1") == ["a finished run is final (attempts.txt on origin/main)"]
    (repo / "docs/out/answers.json").unlink()  # deleting the results changes nothing
    assert "a finished run is final (attempts.txt on origin/main)" in cs.refusals([], "b1")
    git(repo, "checkout", "--", "docs/out/answers.json")

    cs.attempt("watchdog: void: unloaded qwen2.5:14b-8k at t")
    cs.publish("data: void", cs.OUT / cs.LOG)
    (repo / "docs/a.json").write_text("changed", encoding="utf-8")
    monkeypatch.setattr(cs, "commit_gib", lambda: 30.5)
    monkeypatch.setattr(cs, "PROMPTS_SHA256", "registered")
    assert cs.refusals([], "b1") == [
        "docs/a.json is not committed unchanged",
        "committed memory 30.50 GB > 28.0 GB",
        "the prompts differ from the registered ones (PROMPTS_SHA256)",
    ]
    # an amendment after a void attempt (whose answers were public) is refused too
    git(repo, "commit", "-q", "-am", "amended after the void attempt")
    git(repo, "push", "-q", "origin", "main")
    assert "the registered files changed since the first attempt started" in cs.refusals([], "b1")
    # deleting the log (or editing a line of it) would lift every refusal that reads it
    edited = "docs/out/attempts.txt on origin/main was edited or deleted, not only appended to"
    assert edited not in cs.refusals([], "b1")
    git(repo, "rm", "-q", "docs/out/attempts.txt")
    git(repo, "commit", "-q", "-m", "log deleted")
    git(repo, "push", "-q", "origin", "main")
    assert edited in cs.refusals([], "b1")
    monkeypatch.setattr(cs, "commit_gib", lambda: None)
    monkeypatch.setattr(cs.sys, "platform", "win32")
    assert "committed memory could not be read" in cs.refusals([], "b1")


def test_main_runs_publishes_then_summarises_only_after_the_watchdog_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    head = "a" * 40  # git faked: scripts/verify_staged.sh runs this in an export with no repo

    def fake_git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 0, f"{head}\n" if args[0] == "rev-parse" else "")

    monkeypatch.setattr(cs, "git", fake_git)
    monkeypatch.setattr(cs, "server", lambda: {"version": {"version": "x"}})
    monkeypatch.setattr(cs, "refusals", lambda items, b: ["the prereg is not committed"])
    assert cs.main(["run"]) == 1
    assert "refused:\n- the prereg is not committed" in capsys.readouterr().err

    published: list[tuple[str, ...]] = []

    async def fake_run(items: list[dict[str, Any]], head: str, b: str) -> dict[str, Any]:
        cs.attempt(f"started at {head} on {b}")
        answers = [a | {"flag": "refused", "citations": []} for a in items[:2]]
        return {"answers": answers, "largest prompt of one request (tokens)": 1200}

    monkeypatch.setattr(cs, "refusals", lambda items, b: [])
    monkeypatch.setattr(cs, "run", fake_run)
    monkeypatch.setattr(cs, "publish", lambda m, *paths: published.append((m, *map(str, paths))))
    monkeypatch.setattr(cs, "OUT", tmp_path)
    assert cs.main(["run"]) == 0
    assert "nothing is summarised yet" in capsys.readouterr().out
    saved = json.loads((tmp_path / "answers.json").read_text(encoding="utf-8"))
    assert len(saved["answers"]) == 2
    assert saved["server"] == {"version": {"version": "x"}}
    assert saved["head"] == head
    assert saved["prompts sha256"] == cs.PROMPTS_SHA256
    log = cs.log_lines((tmp_path / "attempts.txt").read_text(encoding="utf-8"))
    assert log == [
        f"started at {saved['head']} on ollama x judge None",
        "finished: answers.json written",
    ]
    assert published == [
        (
            "data: S24o answers, the registered run",
            str(tmp_path / "answers.json"),
            str(tmp_path / "attempts.txt"),
        )
    ]
    assert not (tmp_path / "summary.json").exists()
    for name in ("attempts.txt", "answers.json"):  # LF only, or the pre-commit hook rejects it
        assert b"\r" not in (tmp_path / name).read_bytes()

    monkeypatch.setattr(cs, "committed", lambda path: True)
    monkeypatch.setattr(cs, "on_origin", lambda: True)
    assert cs.main(["summary"]) == 1  # no watchdog line yet
    assert "watchdog: none" in capsys.readouterr().err
    cs.attempt("watchdog: void: unloaded")
    assert cs.main(["summary"]) == 1
    cs.attempt("watchdog: none")
    assert cs.main(["summary"]) == 1  # the line after `finished` voided it: no summary
    (tmp_path / "attempts.txt").write_text(
        "t1 started at x on y\nt2 finished: answers.json written\nt3 watchdog: none\n",
        encoding="utf-8",
    )
    assert cs.main(["summary"]) == 0
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["run"]["largest prompt of one request (tokens)"] == 1200

    # with a final log, each remaining guard still refuses on its own
    (tmp_path / "summary.json").unlink()
    for name, fake in (
        ("committed", lambda path: path.name != "attempts.txt"),
        ("committed", lambda path: path.name != "answers.json"),
        ("on_origin", lambda: False),
    ):
        monkeypatch.setattr(cs, name, fake)
        assert cs.main(["summary"]) == 1
        assert "A void run gets no summary" in capsys.readouterr().err
        monkeypatch.setattr(cs, name, lambda *a: True)
    monkeypatch.setattr(
        cs, "git", lambda *a: subprocess.CompletedProcess(a, int(a[0] == "diff"), "", "")
    )
    assert cs.main(["summary"]) == 1
    assert "the check's code changed since the run" in capsys.readouterr().err
    assert not (tmp_path / "summary.json").exists()


def test_the_published_s24o_summary_is_what_the_code_makes_of_its_answers() -> None:
    # S24o's `summary` refuses after 9e0ad5f by design; this pins its file to today's code
    out = cs.RESULTS / "citation-support"
    data = json.loads((out / "answers.json").read_text(encoding="utf-8"))
    made = cs.summarize(data["answers"], data["largest prompt of one request (tokens)"])
    # S24p's code (29ab8b1) added two keys after S24o's run (README, S24o's section)
    for key in ("catch set, distinct questions caught", "by file (first seen)"):
        del made["secondary"][key]
    text = json.dumps(made, ensure_ascii=False, indent=1) + "\n"  # as cs.write writes it
    assert text == (out / "summary.json").read_text(encoding="utf-8")


def test_a_commit_read_from_a_file_reaches_git_only_as_a_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    planted = "--output=pwned"  # someone with push access edits attempts.txt or answers.json
    calls: list[tuple[str, ...]] = []

    def fake_git(*args: str) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        out = f"t started at {planted} on b1\n" if args[0] == "show" else ""
        return subprocess.CompletedProcess(args, 0, out, "")

    monkeypatch.setattr(cs, "git", fake_git)
    monkeypatch.setattr(cs, "commit_gib", lambda: 20.0)
    monkeypatch.setattr(cs, "prompts_sha256", lambda items: cs.PROMPTS_SHA256)
    monkeypatch.setattr(cs, "CACHE", tmp_path / "cache")
    assert "the first `started` line names no commit hash" in cs.refusals([], "b1")

    monkeypatch.setattr(cs, "OUT", tmp_path)
    monkeypatch.setattr(cs, "committed", lambda path: True)
    monkeypatch.setattr(cs, "on_origin", lambda: True)
    (tmp_path / "attempts.txt").write_text(
        "t1 started at x on y\nt2 finished: x\nt3 watchdog: none\n", encoding="utf-8"
    )
    (tmp_path / "answers.json").write_text(json.dumps({"head": planted}), encoding="utf-8")
    assert cs.main(["summary"]) == 1
    assert "not a commit hash" in capsys.readouterr().err
    assert not any(planted in arg for call in calls for arg in call)
    assert cs.is_hash("1f4220e")
    assert cs.is_hash("a" * 40)
    assert not any(map(cs.is_hash, ("1f4220", "A" * 40, "a" * 41, "abc1234\n", None)))


class Supporting(Provider):
    """A judge that finds every citation supported (and says hello to the isolate request)."""

    name = "supporting"
    supported_params: ClassVar[frozenset[str]] = frozenset({"temperature", "seed", "max_tokens"})
    checked = False

    async def preflight(self) -> None:
        self.checked = True

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        assert self.checked, "preflight first"
        text = "Hello" if prompt.system is None else '{"reason": "r", "verdict": "supported"}'
        tokens = 5 if prompt.system is None else len(prompt.user) // 3
        return Completion(text=text, model=self.model, finish_reason="stop", input_tokens=tokens)


def test_run_checks_each_answer_through_an_isolated_cached_judge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = Supporting("m")
    unloaded: list[str] = []
    monkeypatch.setattr(cs, "make_provider", lambda spec, base_url: provider)
    monkeypatch.setattr(cs.cli, "_unload", lambda spec, host: unloaded.append(spec))
    monkeypatch.setattr(cs, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(cs, "OUT", tmp_path / "out")
    items = [a for a in cs.answers() if a["id"] in ("id-22", "id-19", "un-en-1")][:4]
    published: list[str] = []
    monkeypatch.setattr(cs, "publish", lambda message, *paths: published.append(message))
    out = asyncio.run(cs.run(items, "abc", "ollama x judge y"))
    assert published == ["data: S24o attempt started (scripts/citation_support.py run)"]
    flags = [(a["id"], a["flag"]) for a in out["answers"]]
    # S21's id-19 cites Pasal 23 ayat 1, which doesn't exist; the 8k run's cites Pasal 33
    assert flags == [
        ("id-19", "not_supported"),
        ("id-22", "supported"),
        ("un-en-1", "refused"),
        ("id-19", "supported"),
    ]
    assert out["largest prompt of one request (tokens)"] > 100  # a real prompt, not "Hi" (5)
    assert unloaded == [cs.JUDGE]
    assert any((tmp_path / "cache").iterdir())
    log = (tmp_path / "out/attempts.txt").read_text(encoding="utf-8")
    assert cs.log_lines(log) == ["started at abc on ollama x judge y"]
