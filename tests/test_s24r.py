"""S24r: S24o's check with a revised question (src/pdp_rag_eval/support_s24r.py), its
development record and its test study (scripts/citation_support_s24r.py). No model runs here."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, ClassVar

import pytest
from evalkit.cache import ResponseCache
from evalkit.judge.core import Judge
from evalkit.prompts import Prompt
from evalkit.providers.base import Completion, GenerationParams, Provider

from pdp_rag_eval import generate, law, support, support_s24r

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("s24r", SCRIPTS / "citation_support_s24r.py")
assert spec is not None
assert spec.loader is not None
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)
cs = r.cs
DEV = ROOT / "docs/results/citation-support-s24r-dev"


@pytest.fixture
def arm(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Switch arms inside a test; citation_support's settings and check module put back."""
    for key in {k for s in cs.STUDIES.values() for k in s}:
        monkeypatch.setattr(cs, key, getattr(cs, key))
    monkeypatch.setattr(cs, "support", support)
    return r.use


def test_importing_s24r_leaves_the_other_studies_and_the_answer_script_alone() -> None:
    fresh = importlib.util.spec_from_file_location("fresh", SCRIPTS / "citation_support.py")
    assert fresh is not None
    assert fresh.loader is not None
    plain = importlib.util.module_from_spec(fresh)
    fresh.loader.exec_module(plain)
    assert cs.STUDIES["s24p"] == plain.STUDIES["s24p"]
    assert set(plain.STUDIES) == {"s24p"}  # the file itself gains no study
    assert (cs.NAME, cs.JUDGE, cs.support) == ("S24o", plain.JUDGE, support)
    # new_answers.py is pointed at S24r's own folder and cache, not S24p's
    assert r.na.OUT == ROOT / "docs/results/new-answers-s24r"
    assert r.na.CACHE == ROOT / "data/cache/s24r-answers"


def test_the_test_is_s24ps_study_on_other_answers() -> None:
    p, s, o = cs.STUDIES["s24p"], cs.STUDIES["s24r"], cs.STUDIES["s24r-original"]
    changed = {k for k in s if p.get(k) != s[k]}
    assert changed == {
        "NAME", "OUT", "PREREG", "CACHE", "FILES", "INPUTS", "PROMPTS_SHA256", "CATCH_FIT",
        "CATCH_MISS",
    }  # fmt: skip
    assert {k for k in s if s[k] != o[k]} - {"PROMPTS_SHA256"} == {"NAME", "OUT", "CACHE"}
    # the same judge, server, check file, catch set by code, floors and thresholds as S24p
    for key in ("SAME_SERVER_AS", "SAME_CHECK_AS", "CATCH_BY_CODE", "PRIMARY", "MIN_CATCH"):
        assert s[key] == p[key]
    assert s["FILES"] == (
        "new-answers-s24r/llama3.2-3b.json",
        "new-answers-s24r/qwen2.5-3b.json",
        "new-answers-s24r/gemma3-4b.json",
    )
    assert set(s["INPUTS"]) - set(cs.INPUTS) == {
        r.HERE,
        r.MODULE,
        "scripts/new_answers.py",
        "scripts/citation_support_s24q.py",
    }


def test_the_thresholds_are_s24ps_integers_as_shares(arm: Any) -> None:
    arm("revised")
    # fit at caught / size >= 17/23, misses at <= 10/23, exactly (prereg, "The rule")
    assert cs.verdict(17, 17, 178, 0.0, False, of=23) == "fit as a screen"
    assert cs.verdict(16, 0, 178, 0.0, False, of=23) == "partial"
    assert cs.verdict(10, 0, 178, 0.0, False, of=23) == "misses"
    assert cs.verdict(11, 0, 178, 0.0, False, of=15) == "partial"  # 11/15 < 17/23
    assert cs.verdict(12, 0, 178, 0.0, False, of=15) == "fit as a screen"
    assert cs.verdict(6, 0, 178, 0.0, False, of=15) == "misses"
    assert cs.verdict(7, 0, 178, 0.0, False, of=15) == "partial"  # 7/15 > 10/23
    assert cs.verdict(8, 4, 40, 0.0, False, of=10) == "fit as a screen"
    assert cs.verdict(8, 5, 40, 0.0, False, of=10) == (
        "catches, but flags too many correct answers"
    )
    assert cs.verdict(30, 0, 178, 0.0, False, of=9) == "too few to tell"
    assert cs.verdict(30, 0, 39, 0.0, False, of=30) == "too few to tell"


def test_plan_gives_the_registered_counts_and_both_prompt_hashes(
    arm: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    # docs/prereg-s24r-revised-question.md, Part 2; a change is an amendment
    assert r.main(["plan"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "distinct answers": 297,
        "refusals (not checked)": 59,
        "answers without a bracketed citation": 83,
        "citations": 190,
        "citations of a clause the law doesn't have (no request)": 10,
        "range citations": 0,
        "catch set": 22,
        "catch set by tier": {"no-gold": 21, "unanswerable": 1},
        "catch set, distinct questions": 16,
        "fully correct answers": 113,
        "fully correct, distinct questions": 73,
        "every citation valid, no gold article cited": [],
        "prompts sha256, revised": cs.STUDIES["s24r"]["PROMPTS_SHA256"],
        "prompts sha256, original": cs.STUDIES["s24r-original"]["PROMPTS_SHA256"],
        "frozen version": "v1",
        "its sha256": "a74982b22b2dc7fb5462926c0e9cbb91098bcd67f596ec8997393d46d4ebe5aa",
    }
    assert cs.STUDIES["s24r"]["PROMPTS_SHA256"].startswith("8c50e310")
    assert cs.STUDIES["s24r-original"]["PROMPTS_SHA256"].startswith("0927ca6b")
    # the fresh answers were made from S24p's prompts, byte for byte
    for name in cs.STUDIES["s24r"]["FILES"]:
        data = json.loads((cs.RESULTS / name).read_text(encoding="utf-8"))
        assert data["prompts sha256"] == r.na.prompts_sha256(r.na.suite()[0])
        assert data["prompts sha256"].startswith("1b030262")


def test_the_rule_in_counts_at_22_and_113(arm: Any) -> None:
    arm("revised")
    # Part 2: fit at 17 or more of 22 and at most 11 of 113; misses at 9 or fewer
    assert cs.verdict(17, 11, 113, 0.0, False, of=22) == "fit as a screen"
    assert cs.verdict(17, 12, 113, 0.0, False, of=22) == (
        "catches, but flags too many correct answers"
    )
    assert cs.verdict(16, 0, 113, 0.0, False, of=22) == "partial"
    assert cs.verdict(10, 0, 113, 0.0, False, of=22) == "partial"
    assert cs.verdict(9, 0, 113, 0.0, False, of=22) == "misses"


def test_use_gives_citation_support_the_arms_check(arm: Any) -> None:
    arm("revised")
    assert (cs.support, cs.NAME, cs.CACHE.name) == (support_s24r, "S24r", "s24r")
    arm("original")
    assert (cs.support, cs.OUT.name) == (support, "citation-support-s24r-original")
    assert cs.JUDGE == "ollama:qwen2.5:14b-8k"


def law_and_answer() -> tuple[dict[int, law.Pasal], str, str]:
    pasals = {p.number: p for p in law.load(ROOT / "data/uu-27-2022.txt")}
    answer = "You may ask for deletion [Pasal 8]. Also [Pasal 8; Pasal 99]."
    return pasals, "Can I have my data deleted?", answer


def test_the_revised_prompt_changes_only_the_system_prompt_and_the_request() -> None:
    pasals, question, answer = law_and_answer()
    old = support.requests(question, answer, pasals)
    for version in support_s24r.VERSIONS:
        new = support_s24r.requests(question, answer, pasals, version)
        assert [(a, b) for a, b, _ in new] == [(a, b) for a, b, _ in old]
        assert new[1][2] is None  # Pasal 99 doesn't exist: no request
        sent, before = new[0][2], old[0][2]
        assert sent is not None
        assert before is not None
        assert sent.user.split("\n\n")[:4] == before.user.split("\n\n")[:4]
        assert sent.system != before.system
        assert "about what the question asks" in sent.user
        assert "[Pasal 8]" in sent.user.split("\n\n")[-1]
    assert support_s24r.requests(question, generate.REFUSAL["en"], pasals) == []


def test_the_frozen_version_is_the_registered_one() -> None:
    # docs/prereg-s24r-revised-question.md, Part 1; a change is an amendment
    assert support_s24r.FROZEN == "v1"
    assert r.version_sha256(support_s24r.FROZEN) == (
        "a74982b22b2dc7fb5462926c0e9cbb91098bcd67f596ec8997393d46d4ebe5aa"
    )


class Replying(Provider):
    """A judge that sends the given replies in order (the throwaway "Hi" aside)."""

    name = "replying"
    supported_params: ClassVar[frozenset[str]] = frozenset({"temperature", "seed", "max_tokens"})

    def __init__(self, replies: list[str | None]) -> None:
        super().__init__("qwen2.5:14b-8k")
        self.replies = replies

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        if prompt == support.ISOLATE:
            return Completion(text="Hello!", model=self.model, finish_reason="stop")
        text = self.replies.pop(0)
        if text is None:
            raise OSError("server down")
        return Completion(text=text, model=self.model, finish_reason="stop", input_tokens=900)


def checked(replies: list[str | None], tmp_path: Path) -> dict[str, Any]:
    pasals, question, answer = law_and_answer()
    provider = support_s24r.isolate(Replying(replies))
    judge = Judge(provider, params=GenerationParams(temperature=0.0), cache=ResponseCache(tmp_path))
    out: dict[str, Any] = asyncio.run(support_s24r.check(judge, question, answer, pasals))
    return out


def test_check_reads_the_revised_reply_shape(tmp_path: Path) -> None:
    reply = json.dumps(
        {
            "question_asks": "deletion",
            "excerpt_is_about": "the right to information",
            "reason": "Pasal 8 is about ending processing, not deletion.",
            "verdict": "not_supported",
        }
    )
    out = checked([reply], tmp_path)
    assert out["flag"] == "not_supported"
    first, second = out["citations"]
    assert (first["verdict"], first["by"], first["reasks"]) == ("not_supported", "judge", 0)
    assert first["replies"] == [reply]  # the two named points stay on record, raw
    assert (second["cite"], second["by"], second["verdict"]) == (
        "Pasal 99",
        "check",
        "not_supported",
    )


def test_check_asks_again_then_errors_and_a_dead_server_is_a_crash(tmp_path: Path) -> None:
    bad = '{"question_asks": "x", "verdict": "supported"}'  # no reason
    out = checked([bad, bad, bad], tmp_path / "a")
    assert (out["citations"][0]["verdict"], out["citations"][0]["reasks"]) == ("error", 2)
    assert out["flag"] == "not_supported"  # the missing clause outranks an error
    with pytest.raises(RuntimeError, match="judge request failed"):
        checked([None, None, None], tmp_path / "b")
    pasals, question, _ = law_and_answer()
    judge = Judge(Replying([]), params=GenerationParams(), cache=ResponseCache(tmp_path / "c"))
    refused = asyncio.run(support_s24r.check(judge, question, generate.REFUSAL["en"], pasals))
    assert refused == {"flag": "refused", "citations": []}
    none = asyncio.run(support_s24r.check(judge, question, "No brackets here.", pasals))
    assert none == {"flag": "no_citation", "citations": []}


def item(qid: str, catch: str | None, correct: bool, verdict: str) -> dict[str, Any]:
    cites = [{"cite": "Pasal 33", "verdict": verdict, "reason": "r", "by": "judge", "reasks": 0}]
    return {
        "id": qid,
        "answer": f"It is [Pasal 33] ({qid}).",
        "files": ["x.json"],
        "catch": catch,
        "fully_correct": correct,
        "wrong_citations": ["Pasal 33"] if catch else [],
        "citations": cites,
        "flag": verdict,
    }


def test_paired_counts_and_refuses_other_answers(arm: Any) -> None:
    arm("revised")
    now = [
        item("a", "no-gold", False, "not_supported"),
        item("b", "no-gold", False, "supported"),
        item("c", None, True, "not_supported"),
    ]
    before = [
        item("a", "no-gold", False, "supported"),
        item("b", "no-gold", False, "supported"),
        item("c", None, True, "supported"),
    ]
    out = r.paired(now, before)
    assert out["catch set, caught"] == {
        "both": 0,
        "revised only": 1,
        "original only": 0,
        "neither": 1,
        "exact McNemar p": 1.0,
    }
    assert out["fully correct, flagged"]["revised only"] == 1
    with pytest.raises(ValueError, match="same answers"):
        r.paired(now, before[:2])


def test_the_revised_summary_needs_the_original_arms_first(
    arm: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    arm("revised")
    out, other = tmp_path / "revised", tmp_path / "original"
    out.mkdir()
    other.mkdir()
    head = "b" * 40
    rows = [item("a", "no-gold", False, "not_supported")]
    for folder in (out, other):
        body = {"head": head, "answers": rows, "largest prompt of one request (tokens)": 900}
        (folder / "answers.json").write_text(json.dumps(body), encoding="utf-8")
    monkeypatch.setitem(cs.STUDIES["s24r"], "OUT", out)
    monkeypatch.setitem(cs.STUDIES["s24r-original"], "OUT", other)
    steps: list[list[str]] = []

    def fake_main(argv: list[str]) -> int:
        steps.append(argv)
        cs.write(cs.OUT / "summary.json", {"verdict": "v"})
        return 0

    monkeypatch.setattr(cs, "main", fake_main)
    calls: list[tuple[str, ...]] = []
    changed = {"code": 0}

    def fake_git(*args: str) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(
            args, changed["code"] if args[0] == "diff" else 0, "", ""
        )

    monkeypatch.setattr(cs, "git", fake_git)
    assert r.main(["summary"]) == 1  # the original arm has no summary yet
    assert steps == []
    assert r.main(["summary", "--arm", "original"]) == 0
    assert steps == [["summary", "--study", "s24r-original"]]
    assert r.main(["summary"]) == 0
    assert steps[-1] == ["summary", "--study", "s24r"]
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    pairs = summary["s24r"]["against S24o's question, the same answers"]
    assert pairs["catch set, caught"]["both"] == 1
    assert (
        "diff",
        "--quiet",
        head,
        "--",
        r.HERE,
        r.MODULE,
        "scripts/citation_support_s24q.py",
    ) in calls
    changed["code"] = 1
    assert r.main(["summary"]) == 1  # this study's code changed since the run


@pytest.mark.parametrize("path", sorted(DEV.glob("v*.json")), ids=lambda p: p.stem)
def test_each_dev_record_is_its_version_and_what_the_code_makes_of_it(path: Path, arm: Any) -> None:
    cs.use("s24p")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert (data["system"], data["request"]) == support_s24r.VERSIONS[data["version"]]
    assert data["version sha256"] == r.version_sha256(data["version"])
    made = cs.summarize(data["answers"], data["run"]["largest prompt of one request (tokens)"])
    assert (data["primary"], data["verdict by S24p's rule"]) == (made["primary"], made["verdict"])
    # the same 312 answers, read the same way as S24p's run
    before = json.loads((cs.OUT / "answers.json").read_text(encoding="utf-8"))["answers"]
    assert r.paired(data["answers"], before) is not None


@pytest.mark.parametrize("which", ["original", "revised"])
def test_the_published_s24r_summaries_are_what_the_code_makes_of_their_answers(
    which: str, arm: Any
) -> None:
    arm(which)
    data = json.loads((cs.OUT / "answers.json").read_text(encoding="utf-8"))
    made = cs.summarize(data["answers"], data["largest prompt of one request (tokens)"])
    if which == "revised":
        other = cs.STUDIES["s24r-original"]["OUT"] / "answers.json"
        original = json.loads(other.read_text(encoding="utf-8"))["answers"]
        made["s24r"] = {
            "against S24o's question, the same answers": r.paired(data["answers"], original)
        }
    text = json.dumps(made, ensure_ascii=False, indent=1) + "\n"  # as cs.write writes it
    assert text == (cs.OUT / "summary.json").read_text(encoding="utf-8")
    assert made["verdict"] == {"revised": "catches, but flags too many correct answers"}.get(
        which, "partial"
    )
