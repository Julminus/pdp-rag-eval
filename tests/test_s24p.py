"""S24p: the new answers (scripts/new_answers.py) and S24o's check run on them with a catch
set defined by code (scripts/citation_support.py --study s24p)."""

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

from pdp_rag_eval import evaluate, generate, law

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


na = load("new_answers")
cs = load("citation_support")
G = evaluate.Gold


@pytest.fixture
def s24p(monkeypatch: pytest.MonkeyPatch) -> None:
    """S24p's settings, put back after the test."""
    for key, value in cs.STUDIES["s24p"].items():
        monkeypatch.setattr(cs, key, value)


def test_s24p_plan_gives_the_registered_counts_and_prompt_hash(s24p: None) -> None:
    # the numbers docs/prereg-s24p-new-answers.md (Part 2) registers; a change is an amendment
    assert cs.plan(list(cs.answers())) == {
        "distinct answers": 312,
        "refusals (not checked)": 43,
        "answers without a bracketed citation": 52,
        "citations": 266,
        "citations of a clause the law doesn't have (no request)": 7,
        "range citations": 0,
        "catch set": 23,
        "catch set by tier": {"no-gold": 23, "unanswerable": 0},
        "catch set, distinct questions": 15,
        "fully correct answers": 178,
        "fully correct, distinct questions": 82,
        "every citation valid, no gold article cited": [],
        "prompts sha256": "f6ccc5b9bf564b55e27c040960d5ef5c0eb15590a93be7ed8873a544d3e586dd",
    }


def test_the_published_s24p_summary_is_what_the_code_makes_of_its_answers(s24p: None) -> None:
    # `summary`'s git guard covers two files; this pins the published file to all the code
    data = json.loads((cs.OUT / "answers.json").read_text(encoding="utf-8"))
    made = cs.summarize(data["answers"], data["largest prompt of one request (tokens)"])
    text = json.dumps(made, ensure_ascii=False, indent=1) + "\n"  # as cs.write writes it
    assert text == (cs.OUT / "summary.json").read_text(encoding="utf-8")


def test_the_prompts_are_s24ls_default_arm_rebuilt_from_its_recorded_contexts() -> None:
    # all 110 hit the reply cache of S24l's default arm (docs/prereg-s24p-new-answers.md),
    # so this is that run's prompts byte for byte; the hash pins them
    s, shown = na.suite()
    assert len(s.cases) == 110
    assert na.prompts_sha256(s) == (
        "1b030262b97409f39f25220ffdf7df62e913c9f337f7567e885a4ea365cfa9d9"
    )
    recorded = na.contexts()
    assert all([generate.label(h) for h in shown[i]] == recorded[i] for i in shown)
    first = s.cases[0]
    assert first.system == generate.system("id")
    assert "[Pasal" in first.context


def test_contexts_refuse_another_setup_or_disagreeing_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = {"strategy": "structural", "retriever": "dense", "reranker": None, "k": 5}

    def write(name: str, retrieval: dict[str, Any], context: list[str], **extra: Any) -> None:
        body = {"retrieval": retrieval, "questions": {"un-en-1": {"context": context}}, **extra}
        (tmp_path / name).write_text(json.dumps(body), encoding="utf-8")

    monkeypatch.setattr(na, "CONTEXTS", ("a.json", "b.json"))
    write("a.json", setup, ["Pasal 5"])
    write("b.json", setup, ["Pasal 5"])
    assert na.contexts(tmp_path) == {"un-en-1": ["Pasal 5"]}
    write("b.json", setup, ["Pasal 6"])
    with pytest.raises(ValueError, match="disagree"):
        na.contexts(tmp_path)
    write("b.json", setup | {"reranker": "r"}, ["Pasal 5"])
    with pytest.raises(ValueError, match="not the default setup"):
        na.contexts(tmp_path)
    write("b.json", setup, ["Pasal 5"], variants=["sentences"])
    with pytest.raises(ValueError, match="not the default setup"):
        na.contexts(tmp_path)


class Answering(Provider):
    """A generator that answers every question with one fixed reply."""

    name = "answering"
    supported_params: ClassVar[frozenset[str]] = frozenset({"temperature", "seed", "max_tokens"})
    reply = "Ya [Pasal 5]."

    async def preflight(self) -> None:
        pass

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        return Completion(
            text=self.reply,
            model=self.model,
            input_tokens=10,
            output_tokens=2,
            finish_reason="stop",
        )


def test_generate_writes_the_checked_answers_and_unloads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    unloaded: list[str] = []
    monkeypatch.setattr(na, "make_provider", lambda spec, base_url: Answering(spec))
    monkeypatch.setattr(na.cli, "_unload", lambda spec, host: unloaded.append(spec))
    monkeypatch.setattr(na, "OUT", tmp_path / "out")
    monkeypatch.setattr(na, "CACHE", tmp_path / "cache")
    assert na.main(["generate", "ollama:m:1b"]) == 0
    assert unloaded == ["ollama:m:1b"]
    data = json.loads((tmp_path / "out/m-1b.json").read_text(encoding="utf-8"))
    assert data["generator"] == "ollama:m:1b"
    assert data["max_tokens_used"] == 12
    rows = data["questions"]
    assert len(rows) == 110
    # Pasal 5 is gold for some questions, not others; never refused; checked like generate's
    assert rows["un-en-1"]["answerable"] is False
    assert "gold_cited" not in rows["un-en-1"]
    assert {r["cited"] == ["Pasal 5"] and not r["refused"] for r in rows.values()} == {True}
    assert {r["gold_cited"] for r in rows.values() if r["answerable"]} == {True, False}
    assert b"\r" not in (tmp_path / "out/m-1b.json").read_bytes()


def test_generate_writes_nothing_when_an_answer_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class Failing(Answering):
        async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
            from evalkit.providers.base import ProviderError

            raise ProviderError("down", retryable=False)

    monkeypatch.setattr(na, "make_provider", lambda spec, base_url: Failing(spec))
    monkeypatch.setattr(na.cli, "_unload", lambda spec, host: None)
    monkeypatch.setattr(na, "OUT", tmp_path / "out")
    monkeypatch.setattr(na, "CACHE", tmp_path / "cache")
    assert na.main(["generate", "ollama:m:1b"]) == 1
    assert "gave no answer" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_the_catch_set_by_code() -> None:
    index = generate.clause_index(law.load(ROOT / "data/uu-27-2022.txt"))
    gold = {"q": (G(43, 1), G(40, None))}

    def tier(qid: str, answer: str) -> tuple[tuple[str, ...], str | None]:
        result: tuple[tuple[str, ...], str | None] = cs.by_code(qid, answer, gold, index)
        return result

    # an answerable question, no gold article cited, a clause the law has: every real one
    assert tier("q", "It is [Pasal 33] and [Pasal 23 ayat 1].") == (("Pasal 33",), "no-gold")
    # a gold article cited (any clause of it, even one that doesn't exist): not in the set
    assert tier("q", "It is [Pasal 33] and [Pasal 43 ayat 2].") == ((), None)
    assert tier("q", "It is [Pasal 33] and [Pasal 43 ayat 9].") == ((), None)
    # only clauses the law lacks: the check catches them itself, so no catch to make
    assert tier("q", "It is [Pasal 23 ayat 1].") == ((), None)
    assert tier("q", "No citation.") == ((), None)
    assert tier("q", "Not found in the PDP Law. [Pasal 33]") == ((), None)  # a refusal
    # a question the law doesn't answer: any real citation is wrong
    assert tier("un-en-1", "It is [Pasal 57 ayat 2], [Pasal 99].") == (
        ("Pasal 57 ayat 2",),
        "unanswerable",
    )
    assert tier("un-en-1", "It is [Pasal 99].") == ((), None)
    assert tier("un-en-1", "Not found in the PDP Law.") == ((), None)


def test_gold_clauses_reads_clauses_as_generate_reads_retrieval() -> None:
    gold = {"q": (G(43, 1), G(40, None))}
    assert cs.gold_clauses("q", ["Pasal 43 ayat 1", "Pasal 40 ayat 2", "Pasal 43"], gold)
    assert not cs.gold_clauses("q", ["Pasal 43 ayat 1", "Pasal 43 ayat 2"], gold)


def test_the_s24p_verdict_uses_s24os_shares_and_floors(s24p: None) -> None:
    assert cs.verdict(8, 0, 40, 0.0, False, of=10) == "fit as a screen"  # 0.80 >= 11/15
    assert cs.verdict(11, 4, 40, 0.0, False, of=15) == "fit as a screen"  # as S24o
    assert cs.verdict(11, 5, 40, 0.0, False, of=15) == "catches, but flags too many correct answers"
    assert cs.verdict(7, 0, 40, 0.0, False, of=10) == "partial"  # 0.70 < 0.733
    assert cs.verdict(5, 0, 40, 0.0, False, of=10) == "partial"  # 0.50 > 7/15
    assert cs.verdict(4, 0, 40, 0.0, False, of=10) == "misses"
    assert cs.verdict(22, 0, 40, 0.0, False, of=30) == "fit as a screen"  # 22/30 = 11/15
    assert cs.verdict(21, 0, 40, 0.0, False, of=30) == "partial"
    assert cs.verdict(15, 0, 40, 0.0, False, of=30) == "partial"
    assert cs.verdict(14, 0, 40, 0.0, False, of=30) == "misses"  # 14/30 = 7/15
    assert cs.verdict(9, 0, 40, 0.0, False, of=9) == "too few to tell"
    assert cs.verdict(10, 0, 39, 0.0, False, of=10) == "too few to tell"
    assert cs.verdict(10, 0, 39, 0.06, False, of=10) == "uninterpretable"  # first


def test_s24p_answers_summarize_with_the_code_tiers(
    s24p: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def row(answer: str, cited: list[str], **checks: Any) -> dict[str, Any]:
        base = {"lang": "en", "answerable": True, "refused": False, "valid": True}
        base |= {"grounded": True, "gold_cited": True, "citation_precision": 1.0}
        return base | {"answer": answer, "cited": cited} | checks

    a = {  # id-23's gold: Pasal 40 ayat 1 and 2, Pasal 9, Pasal 43 ayat 1 (questions.yaml)
        "id-23": row("It is [Pasal 43 ayat 1].", ["Pasal 43 ayat 1"]),
        "id-01": row("It is [Pasal 33].", ["Pasal 33"], gold_cited=False, citation_precision=0.0),
        "un-en-1": row("It is [Pasal 57].", ["Pasal 57"], answerable=False),
    }
    b = {"id-23": row("It is [Pasal 43 ayat 3].", ["Pasal 43 ayat 3"], valid=False)}
    (tmp_path / "a.json").write_text(json.dumps({"questions": a}), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"questions": b | {"x": {"answer": None}}}))
    monkeypatch.setattr(cs, "FILES", ("a.json", "b.json"))
    items = list(cs.answers(tmp_path))
    assert [(x["id"], x["catch"], x["fully_correct"]) for x in items] == [
        ("id-23", None, True),
        ("id-01", "no-gold", False),
        ("un-en-1", "unanswerable", False),
        ("id-23", None, False),
    ]
    assert items[0]["gold_clauses"]
    assert "gold_clauses" not in items[2]
    verdicts = [
        [cs_cite("Pasal 43 ayat 1", "not_supported")],
        [cs_cite("Pasal 33", "not_supported")],
        [cs_cite("Pasal 57", "supported")],
        [cs_cite("Pasal 43 ayat 3", "not_supported", by="check")],
    ]
    checked = [
        x | {"citations": c, "flag": c[0]["verdict"]} for x, c in zip(items, verdicts, strict=True)
    ]
    out = cs.summarize(checked, 1000)
    assert out["primary"] == {
        "caught": "1 of 2",
        "fully correct answers flagged not supported": "1 of 1",
        "flag rate": 1.0,
    }
    assert out["verdict"] == "too few to tell"
    second = out["secondary"]
    assert second["caught by tier"] == {"no-gold": "1 of 1", "unanswerable": "0 of 1"}
    assert second["by file (first seen)"] == {
        "a.json": {"caught": "1 of 2", "fully correct flagged": "1 of 1"},
        "b.json": {"caught": "0 of 0", "fully correct flagged": "0 of 0"},
    }
    assert second["fully correct, every citation a gold clause: flagged"] == "1 of 1"
    plan = cs.plan(items)
    assert plan["catch set by tier"] == {"no-gold": 1, "unanswerable": 1}
    assert "known wrong answers found" not in plan


def cs_cite(name: str, verdict: str, by: str = "judge") -> dict[str, Any]:
    return {"cite": name, "verdict": verdict, "reason": "r", "by": by, "reasks": 0}


def test_s24p_refuses_a_support_module_that_is_not_s24os(
    s24p: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, ...]] = []

    def fake_git(*args: str) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        changed = args[:2] == ("diff", "--quiet") and args[2] == "030a224"
        return subprocess.CompletedProcess(args, 1 if changed else 0, "", "")

    monkeypatch.setattr(cs, "git", fake_git)
    monkeypatch.setattr(cs, "commit_gib", lambda: 20.0)
    monkeypatch.setattr(cs, "prompts_sha256", lambda items: cs.PROMPTS_SHA256)
    monkeypatch.setattr(cs, "CACHE", tmp_path / "cache")
    why = cs.refusals([], cs.SAME_SERVER_AS)
    assert why == [
        "src/pdp_rag_eval/support.py changed since 030a224: not the check S24o registered"
    ]
    assert ("diff", "--quiet", "030a224", "HEAD", "--", "src/pdp_rag_eval/support.py") in calls
    assert cs.refusals([], "b1")[0].startswith("the server is b1, not S24o's (ollama 0.40.18 ")


def test_main_takes_the_study(s24p: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    published: list[str] = []

    async def fake_run(items: list[dict[str, Any]], head: str, b: str) -> dict[str, Any]:
        return {"answers": [], "largest prompt of one request (tokens)": 0}

    monkeypatch.setattr(cs, "server", lambda: {})
    monkeypatch.setattr(cs, "refusals", lambda items, b: [])
    monkeypatch.setattr(cs, "answers", lambda: iter([]))
    monkeypatch.setattr(cs, "run", fake_run)
    monkeypatch.setattr(cs, "publish", lambda m, *paths: published.append(m))
    monkeypatch.setitem(cs.STUDIES["s24p"], "OUT", tmp_path)  # main swaps the study in
    assert cs.main(["run", "--study", "s24p"]) == 0
    assert (tmp_path / "answers.json").exists()
    assert published == ["data: S24p answers, the registered run"]


def test_the_s24p_check_is_s24os_unchanged() -> None:
    # "the same check": support.py is as S24o registered it (030a224) and ran it (e3314cb)
    for commit in ("030a224", "e3314cb"):
        done = subprocess.run(
            ["git", "diff", "--quiet", commit, "HEAD", "--", "src/pdp_rag_eval/support.py"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        if done.returncode > 1:  # a shallow clone (CI) or an exported tree: no such commit
            pytest.skip("no git history with S24o's commits here")
        assert done.returncode == 0, f"support.py changed since {commit}"


def test_with_a_fake_judge_the_s24p_run_reads_new_answers(
    s24p: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Unclear(Provider):
        name = "unclear"
        supported_params: ClassVar[frozenset[str]] = frozenset(
            {"temperature", "seed", "max_tokens"}
        )

        async def preflight(self) -> None:
            pass

        async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
            text = '{"reason": "r", "verdict": "unclear"}' if prompt.system else "Hello"
            return Completion(text=text, model=self.model, finish_reason="stop", input_tokens=9)

    monkeypatch.setattr(cs, "make_provider", lambda spec, base_url: Unclear("m"))
    monkeypatch.setattr(cs.cli, "_unload", lambda spec, host: None)
    monkeypatch.setattr(cs, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(cs, "OUT", tmp_path / "out")
    monkeypatch.setattr(cs, "publish", lambda message, *paths: None)
    item = {"id": "id-23", "answer": "It is [Pasal 43 ayat 1] and [Pasal 23 ayat 1]."}
    out = asyncio.run(cs.run([item], "abc", "b"))
    [checked] = out["answers"]
    assert checked["flag"] == "not_supported"  # Pasal 23 ayat 1 doesn't exist
    assert [c["verdict"] for c in checked["citations"]] == ["unclear", "not_supported"]
