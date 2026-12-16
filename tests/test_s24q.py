"""S24q: S24p's check with gemma3:12b as the judge (scripts/citation_support_s24q.py), and
how support.py reads replies in the shape gemma3:12b writes them (no model runs here)."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, ClassVar

import pytest
from evalkit.judge.core import Judge
from evalkit.judge.parse import JudgmentError
from evalkit.prompts import Prompt
from evalkit.providers.base import Completion, GenerationParams, Provider

from pdp_rag_eval import law, support

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("s24q", SCRIPTS / "citation_support_s24q.py")
assert spec is not None
assert spec.loader is not None
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)
cs = q.cs
DIGEST = "b92b218582c521ba287f38f1d6057dcd3c6cbff036f13cac97b5d861f5e58ec3"


@pytest.fixture
def s24q(monkeypatch: pytest.MonkeyPatch) -> None:
    """S24q's settings, put back after the test (cs.main's `use` sets the same values)."""
    for key, value in cs.STUDIES["s24q"].items():
        monkeypatch.setattr(cs, key, value)


def test_importing_s24q_leaves_s24o_and_s24p_as_they_are() -> None:
    fresh = importlib.util.spec_from_file_location("fresh", SCRIPTS / "citation_support.py")
    assert fresh is not None
    assert fresh.loader is not None
    plain = importlib.util.module_from_spec(fresh)
    fresh.loader.exec_module(plain)
    assert (cs.NAME, cs.JUDGE, cs.NUM_CTX, cs.MAX_COMMIT_GIB) == ("S24o", plain.JUDGE, 8192, 28.0)
    assert cs.INPUTS == plain.INPUTS
    assert cs.STUDIES["s24p"] == plain.STUDIES["s24p"]
    assert set(plain.STUDIES) == {"s24p"}  # the file itself gains no study


def test_only_the_judge_and_what_follows_from_it_change() -> None:
    p, s = cs.STUDIES["s24p"], cs.STUDIES["s24q"]
    changed = {k for k in s if p.get(k, getattr(cs, k)) != s[k]}
    assert changed == {
        "NAME", "OUT", "PREREG", "CACHE", "JUDGE", "SAME_SERVER_AS", "NUM_CTX",
        "MAX_COMMIT_GIB", "INPUTS",
    }  # fmt: skip
    # the same answers, catch set, thresholds, floors, check and registered prompts
    for key in ("FILES", "CATCH_BY_CODE", "PRIMARY", "MIN_CATCH", "MIN_CORRECT"):
        assert s[key] == p[key]
    assert (s["SAME_CHECK_AS"], s["PROMPTS_SHA256"]) == (p["SAME_CHECK_AS"], p["PROMPTS_SHA256"])
    assert s["JUDGE"] == "ollama:gemma3:12b"
    assert s["SAME_SERVER_AS"] == f"ollama 0.40.18 judge {DIGEST}"
    assert s["INPUTS"][: len(cs.INPUTS)] == cs.INPUTS
    assert set(s["INPUTS"]) - set(cs.INPUTS) == {q.HERE, q.S24P}


def test_s24q_plan_is_s24ps_registered_plan(s24q: None) -> None:
    # docs/prereg-s24p-new-answers.md, Part 2: the same answers make the same prompts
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
        "prompts sha256": cs.STUDIES["s24p"]["PROMPTS_SHA256"],
    }


def test_s24q_refuses_another_judge_more_memory_and_unregistered_files(
    s24q: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, ...]] = []

    def fake_git(*args: str) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(cs, "git", fake_git)
    monkeypatch.setattr(cs, "commit_gib", lambda: 20.0)
    monkeypatch.setattr(cs, "prompts_sha256", lambda items: cs.PROMPTS_SHA256)
    monkeypatch.setattr(cs, "CACHE", tmp_path / "cache")
    server = cs.build({"version": {"version": "0.40.18"}, "judge digest": DIGEST})
    assert cs.refusals([], server) == []
    for path in (q.HERE, q.S24P, "docs/prereg-s24q-gemma-judge.md"):
        assert ("ls-files", "--error-unmatch", str(ROOT / path)) in calls
    monkeypatch.setattr(cs, "commit_gib", lambda: 20.5)
    assert cs.refusals([], server) == ["committed memory 20.50 GB > 20.0 GB"]
    qwen = cs.STUDIES["s24p"]["SAME_SERVER_AS"]
    assert cs.refusals([], qwen)[0].startswith(f"the server is {qwen}, not ")


def test_a_request_past_gemmas_4096_tokens_is_uninterpretable(s24q: None) -> None:
    assert cs.summarize([], 4096 - 512)["verdict"] == "too few to tell"
    assert cs.summarize([], 4096 - 511)["verdict"] == "uninterpretable"


def test_the_s24q_thresholds_on_23_and_178(s24q: None) -> None:
    # prereg: fit at 17 of 23 and at most 17 of 178; misses at 10 or fewer
    assert cs.verdict(17, 17, 178, 0.0, False, of=23) == "fit as a screen"
    assert cs.verdict(16, 0, 178, 0.0, False, of=23) == "partial"
    assert cs.verdict(17, 18, 178, 0.0, False, of=23) == (
        "catches, but flags too many correct answers"
    )
    assert cs.verdict(11, 0, 178, 0.0, False, of=23) == "partial"
    assert cs.verdict(10, 0, 178, 0.0, False, of=23) == "misses"
    # the secondary without gemma3:12b's answers: 13 and 100
    assert cs.verdict(10, 10, 100, 0.0, False, of=13) == "fit as a screen"
    assert cs.verdict(9, 0, 100, 0.0, False, of=13) == "partial"
    assert cs.verdict(6, 0, 100, 0.0, False, of=13) == "misses"


def test_mcnemar_exact() -> None:
    assert q.mcnemar(0, 0) == 1.0
    assert q.mcnemar(9, 0) == pytest.approx(2 / 2**9)
    assert q.mcnemar(5, 1) == q.mcnemar(1, 5) == pytest.approx(0.21875)
    assert q.mcnemar(3, 3) == 1.0


def item(qid: str, files: list[str], catch: str | None, correct: bool, verdict: str) -> Any:
    cites = [{"cite": "Pasal 33", "verdict": verdict, "reason": "r", "by": "judge", "reasks": 0}]
    return {
        "id": qid,
        "lang": "en",
        "answer": f"It is [Pasal 33] ({qid}).",
        "files": files,
        "catch": catch,
        "fully_correct": correct,
        "wrong_citations": ["Pasal 33"] if catch else [],
        "valid": True,
        "gold_cited": not catch,
        "citations": cites,
        "flag": verdict,
    }


def test_extra_reports_without_gemmas_answers_and_against_s24p(s24q: None) -> None:
    llama, gemma = "new-answers/llama3.1-8b.json", q.GEMMA
    now = [
        item("a", [llama], "no-gold", False, "not_supported"),
        item("b", [llama, gemma], "no-gold", False, "not_supported"),  # gemma wrote it too
        item("c", [gemma], "no-gold", False, "supported"),
        item("d", [llama], None, True, "not_supported"),
        item("e", [gemma], None, True, "supported"),
    ]
    before = [
        item("a", [llama], "no-gold", False, "supported"),
        item("b", [llama, gemma], "no-gold", False, "supported"),
        item("c", [gemma], "no-gold", False, "not_supported"),
        item("d", [llama], None, True, "supported"),
        item("e", [gemma], None, True, "supported"),
    ]
    out = q.extra(now, 1000, before)
    assert out["without gemma3:12b's answers"]["primary"] == {
        "caught": "1 of 1",
        "fully correct answers flagged not supported": "1 of 1",
        "flag rate": 1.0,
    }
    assert out["gemma3:12b's answers only"]["primary"]["caught"] == "1 of 2"
    pairs = out["against S24p's judge, the same answers"]
    assert pairs["catch set, caught"] == {
        "both": 0,
        "gemma3:12b only": 2,
        "qwen2.5:14b-8k only": 1,
        "neither": 0,
        "exact McNemar p": 1.0,
    }
    assert pairs["fully correct, flagged"]["gemma3:12b only"] == 1
    with pytest.raises(ValueError, match="same answers"):
        q.extra(now, 1000, before[:-1])
    with pytest.raises(ValueError, match="same answers"):  # read as another catch tier
        q.extra(now, 1000, [*before[:-1], item("e", [gemma], "no-gold", False, "supported")])
    other = item("a", [llama], "no-gold", False, "supported") | {"wrong_citations": ["Pasal 9"]}
    with pytest.raises(ValueError, match="same answers"):  # other wrong citations
        q.extra(now, 1000, [other, *before[1:]])


def test_a_subsets_verdict_uses_the_whole_runs_error_rate(s24q: None) -> None:
    llama, gemma = "new-answers/llama3.1-8b.json", q.GEMMA
    mine = [item(f"g{i}", [gemma], None, True, "error") for i in range(3)]
    rest = [item(f"c{i}", [llama], "no-gold", False, "not_supported") for i in range(10)]
    rest += [item(f"k{i}", [llama], None, True, "supported") for i in range(47)]
    out = q.extra(mine + rest, 1000, mine + rest)  # 3 errors of 60 requests: 5%, not over
    assert out["without gemma3:12b's answers"]["verdict"] == "fit as a screen"
    assert out["gemma3:12b's answers only"]["verdict"] == "too few to tell"  # not uninterpretable
    one_more = [*mine, item("g3", [gemma], None, True, "error")]
    out = q.extra(one_more + rest, 1000, one_more + rest)  # 4 of 61: over 5%
    assert out["without gemma3:12b's answers"]["verdict"] == "uninterpretable"
    assert q.extra(rest, 3585, rest)["without gemma3:12b's answers"]["verdict"] == (
        "uninterpretable"
    )


def test_summary_adds_s24qs_section_and_refuses_after_this_file_changed(
    s24q: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "out"
    out.mkdir()
    rows = [item("a", ["x.json"], "no-gold", False, "not_supported")]
    head = "a" * 40
    body = {"head": head, "answers": rows, "largest prompt of one request (tokens)": 900}
    (out / "answers.json").write_text(json.dumps(body), encoding="utf-8")
    (tmp_path / "before.json").write_text(json.dumps({"answers": rows}), encoding="utf-8")
    monkeypatch.setitem(cs.STUDIES["s24q"], "OUT", out)
    monkeypatch.setattr(q, "S24P", str(tmp_path / "before.json"))
    steps: list[list[str]] = []

    def fake_main(argv: list[str]) -> int:
        steps.append(argv)
        cs.write(out / "summary.json", {"verdict": "v"})
        return 0

    monkeypatch.setattr(cs, "main", fake_main)
    monkeypatch.setattr(cs, "OUT", out)
    changed = {"yes": 1}
    calls: list[tuple[str, ...]] = []

    def fake_git(*args: str) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, changed["yes"], "", "")

    monkeypatch.setattr(cs, "git", fake_git)
    assert q.main(["summary"]) == 1
    assert steps == []
    # against the working tree (no "HEAD"), so an uncommitted edit counts; S24p's file too
    code = (q.HERE, q.S24P, "scripts/citation_support.py", "src/pdp_rag_eval/support.py")
    assert calls == [("diff", "--quiet", head, "--", *code)]
    changed["yes"] = 0
    other = [item("z", ["x.json"], "no-gold", False, "not_supported")]
    (tmp_path / "before.json").write_text(json.dumps({"answers": other}), encoding="utf-8")
    assert q.main(["summary"]) == 1  # S24p's file holds other answers: nothing written
    assert steps == []
    (tmp_path / "before.json").write_text(json.dumps({"answers": rows}), encoding="utf-8")
    assert q.main(["summary"]) == 0
    assert steps == [["summary", "--study", "s24q"]]
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["verdict"] == "v"
    assert summary["s24q"]["against S24p's judge, the same answers"]["catch set, caught"]["both"]
    assert q.main(["plan"]) == 0
    assert steps[-1] == ["plan", "--study", "s24q"]


def test_the_published_s24q_summary_is_what_the_code_makes_of_its_answers(s24q: None) -> None:
    # `summary`'s git guard covers four files, but the summary also reads code it doesn't
    # cover (generate.refused, support.citing): this pins the published file to the code.
    data = json.loads((cs.OUT / "answers.json").read_text(encoding="utf-8"))
    largest = data["largest prompt of one request (tokens)"]
    made = cs.summarize(data["answers"], largest)
    made["s24q"] = q.extra(data["answers"], largest, q.before())
    text = json.dumps(made, ensure_ascii=False, indent=1) + "\n"  # as cs.write writes it
    assert text == (cs.OUT / "summary.json").read_text(encoding="utf-8")


# How support.py (unchanged, S24o's) reads gemma3:12b's replies. gemma3:12b fences every JSON
# reply: 866 of 866 of its saved judge replies in llm-evalkit's results are one ```json block.


def fenced(body: str, after: str = "") -> str:
    return f"```json\n{body}\n```{after}"


@pytest.mark.parametrize(
    "text",
    [
        fenced(
            '{"reason": "The excerpt is about deletion, not consent.", "verdict": "not_supported"}'
        ),
        fenced('{"verdict": "supported", "reason": "It says so."}'),  # verdict first
        fenced('{"reason": "It is *not* about \\"consent\\".", "verdict": "not_supported"}'),
        fenced('{\n  "reason": "Ayat ini tentang hak subjek.",\n  "verdict": "unclear"\n}'),
        fenced('{"reason": "r", "verdict": "supported"}', "\n\nI hope this helps."),
        'Here is my answer:\n{"reason": "r", "verdict": "supported"}',
        "Here is my answer:\n\n" + fenced('{"reason": "r", "verdict": "supported"}'),
        '```\n{"reason": "r", "verdict": "supported"}\n```',  # no language tag
        '```JSON\n{"reason": "r", "verdict": "supported"}\n```',
    ],
)
def test_gemma_shaped_replies_parse(text: str) -> None:
    assert support.parse(text)["verdict"] in support.VERDICTS


@pytest.mark.parametrize(
    "text",
    [
        fenced('{"reason": "r", "verdict": "not supported"}'),
        fenced('{"reason": "r", "verdict": "Not_Supported"}'),
        fenced('{"reason": "r", "verdict": "supported "}'),
        fenced('{"reason": "r", "verdict": "supported"}') + "\n" + fenced('{"reason": "r"}'),
        fenced('{"Reason": "r", "Verdict": "supported"}'),
        fenced('{"reason": "", "verdict": "supported"}'),
        fenced('{"reason": "r", "verdict": "supported"}\n{"reason": "r", "verdict": "unclear"}'),
        '```json\n{"reason": "The excerpt says',  # cut off
    ],
)
def test_gemma_replies_the_check_asks_again(text: str) -> None:
    with pytest.raises(JudgmentError):
        support.parse(text)


class Replying(Provider):
    """A judge that sends the given replies in order (the throwaway "Hi" aside)."""

    name = "replying"
    supported_params: ClassVar[frozenset[str]] = frozenset({"temperature", "seed", "max_tokens"})

    def __init__(self, replies: list[str]) -> None:
        super().__init__("gemma3:12b")
        self.replies = replies

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        if prompt == support.ISOLATE:
            return Completion(text="Hello!", model=self.model, finish_reason="stop")
        return Completion(text=self.replies.pop(0), model=self.model, finish_reason="stop")


@pytest.mark.parametrize(
    ("replies", "verdict", "reasks"),
    [
        ([fenced('{"reason": "r", "verdict": "not_supported"}')], "not_supported", 0),
        (
            [
                fenced('{"reason": "r", "verdict": "not supported"}'),
                fenced('{"reason": "r", "verdict": "not_supported"}'),
            ],
            "not_supported",
            1,
        ),
        ([fenced('{"reason": "r", "verdict": "not supported"}')] * 3, "error", 2),
    ],
)
def test_a_fenced_reply_goes_through_the_check(
    pasals: list[law.Pasal], replies: list[str], verdict: str, reasks: int
) -> None:
    by_number = {p.number: p for p in pasals}
    provider = support.isolate(Replying(list(replies)))
    judge = Judge(provider, params=GenerationParams(temperature=0.0, seed=0), concurrency=1)
    out = asyncio.run(support.check(judge, "q", "Must keep it secret [Pasal 36].", by_number))
    [row] = out["citations"]
    assert (row["verdict"], row["reasks"], len(row["replies"])) == (verdict, reasks, reasks + 1)
