"""S24s: S24o's check with more shown to the judge (src/pdp_rag_eval/support_s24s.py), its
development record and its test study (scripts/citation_support_s24s.py). No model runs here."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from evalkit.cache import ResponseCache
from evalkit.judge.core import Judge
from evalkit.providers.base import GenerationParams

from pdp_rag_eval import generate, law, support, support_s24s
from tests.test_s24r import Replying, item

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("s24s", SCRIPTS / "citation_support_s24s.py")
assert spec is not None
assert spec.loader is not None
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
cs = s.cs
DEV = ROOT / "docs/results/citation-support-s24s-dev"
LAW = {p.number: p for p in law.load(ROOT / "data/uu-27-2022.txt")}


@pytest.fixture
def arm(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Switch arms inside a test; citation_support's settings and check module put back."""
    for key in {k for st in cs.STUDIES.values() for k in st}:
        monkeypatch.setattr(cs, key, getattr(cs, key))
    monkeypatch.setattr(cs, "support", support)
    return s.use


def test_importing_s24s_leaves_the_other_studies_and_the_answer_script_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fresh = importlib.util.spec_from_file_location("fresh", SCRIPTS / "citation_support.py")
    assert fresh is not None
    assert fresh.loader is not None
    plain = importlib.util.module_from_spec(fresh)
    fresh.loader.exec_module(plain)
    assert set(plain.STUDIES) == {"s24p"}  # the file itself gains no study
    assert cs.STUDIES["s24p"] == plain.STUDIES["s24p"]
    assert (cs.NAME, cs.JUDGE, cs.support) == ("S24o", plain.JUDGE, support)
    # new_answers.py keeps S24r's folder until `generate` points it at S24s's
    assert s.na.OUT == ROOT / "docs/results/new-answers-s24r"
    monkeypatch.setattr(s.na, "OUT", s.na.OUT)
    monkeypatch.setattr(s.na, "CACHE", s.na.CACHE)
    s.answers_dir()
    assert (s.na.OUT, s.na.CACHE) == (
        ROOT / "docs/results/new-answers-s24s",
        ROOT / "data/cache/s24s-answers",
    )


def test_the_test_is_s24rs_study_on_other_answers() -> None:
    r, t, o = cs.STUDIES["s24r"], cs.STUDIES["s24s"], cs.STUDIES["s24s-original"]
    assert {k for k in t if r[k] != t[k]} == {
        "NAME", "OUT", "PREREG", "CACHE", "FILES", "INPUTS", "PROMPTS_SHA256",
    }  # fmt: skip
    assert {k for k in t if t[k] != o[k]} - {"PROMPTS_SHA256"} == {"NAME", "OUT", "CACHE"}
    # S24r's (and S24p's) judge, server, check file, catch set by code, floors, thresholds
    for key in ("SAME_SERVER_AS", "SAME_CHECK_AS", "CATCH_BY_CODE", "PRIMARY", "MIN_CATCH"):
        assert t[key] == cs.STUDIES["s24p"][key]
    assert (t["CATCH_FIT"], t["CATCH_MISS"]) == (r["CATCH_FIT"], r["CATCH_MISS"])
    assert t["FILES"] == (
        "new-answers-s24s/mistral-7b.json",
        "new-answers-s24s/aya-expanse-8b.json",
        "new-answers-s24s/granite3.3-8b.json",
        "new-answers-s24s/phi4-mini-3.8b.json",
    )
    assert set(t["INPUTS"]) - set(cs.INPUTS) == {
        s.HERE,
        s.MODULE,
        "scripts/new_answers.py",
        "scripts/citation_support_s24q.py",
        "scripts/citation_support_s24r.py",
        "src/pdp_rag_eval/support_s24r.py",
    }


def test_use_gives_citation_support_the_arms_check(arm: Any) -> None:
    arm("shown")
    assert (cs.support, cs.NAME, cs.CACHE.name) == (support_s24s, "S24s", "s24s")
    arm("original")
    assert (cs.support, cs.OUT.name) == (support, "citation-support-s24s-original")
    assert cs.JUDGE == "ollama:qwen2.5:14b-8k"


@pytest.mark.parametrize(
    ("pasal", "text", "refs"),
    [
        (22, "Persetujuan sebagaimana dimaksud pada ayat (1) wajib", [(22, 1)]),
        (67, "sebagaimana dimaksud dalam Pasal 65 ayat (1) dipidana", [(65, 1)]),
        (
            69,
            "sebagaimana dimaksud dalam Pasal 67 dan Pasal 68 dilakukan",
            [(67, None), (68, None)],
        ),
        (22, "sebagaimana dimaksud pada ayat (1) dan ayat (4) dinyatakan", [(22, 1), (22, 4)]),
        (57, "sebagaimana dimaksud pada ayat (2) huruf d paling tinggi", [(57, 2)]),
        (21, "sebagaimana dimaksud dalam Pasal 20 ayat (2) huruf a", [(20, 2)]),
        (15, "sebagaimana dimaksud dalam Pasal 6 sampai dengan Pasal 11 diajukan", []),
        (60, "sebagaimana dimaksud dalam Undang-Undang ini", []),
        (4, "ayat (1) dan sebagaimana dimaksud pada ayat (1) lagi", [(4, 1)]),  # once
    ],
)
def test_references_reads_the_laws_own_pointers(
    pasal: int, text: str, refs: list[tuple[int, int | None]]
) -> None:
    assert support_s24s.references(pasal, text) == refs


def test_the_system_prompt_is_s24os_with_only_the_new_tags_added() -> None:
    new = support_s24s.VERSIONS[support_s24s.FROZEN]
    assert new.startswith(support.SYSTEM.split(" You decide")[0])
    added = " You may also get, for context only, the text of the clauses the excerpt refers to "
    added += "and of the other excerpts the same answer cites."
    tags = "<cited_as>, <excerpt>, <referenced> and <other_cited>"
    undone = new.replace(added, "", 1).replace(tags, "<cited_as> and <excerpt>", 1)
    assert undone.startswith(support.SYSTEM)
    assert undone[len(support.SYSTEM) :].startswith("\n- <referenced> holds")


def test_the_frozen_version_is_the_registered_one() -> None:
    # docs/prereg-s24s-what-the-judge-is-shown.md, Part 1; a change is an amendment
    assert support_s24s.FROZEN == "v1"
    assert s.version_sha256(support_s24s.FROZEN) == (
        "e6e2a0a71675c9d3b6415187f516e5fe4acc07d02603fcbf4684523ed4927eed"
    )


def requests_for(answer: str) -> list[tuple[str, list[str], Any]]:
    return support_s24s.requests("What are the sanctions?", answer, LAW)


def test_the_user_prompt_adds_only_the_two_blocks_between_excerpt_and_question() -> None:
    answer = "Fines up to 2% [Pasal 57 ayat 3], imposed by the agency [Pasal 60]. [Pasal 99]"
    new, old = requests_for(answer), support.requests("What are the sanctions?", answer, LAW)
    assert [(a, b) for a, b, _ in new] == [(a, b) for a, b, _ in old]
    assert new[2][2] is None  # Pasal 99 doesn't exist: no request, and not shown to the others
    for (_, _, sent), (_, _, before) in zip(new[:2], old[:2], strict=True):
        head, tag, ask = before.user.rpartition("</excerpt>\n\n")
        assert sent.user.startswith(head + tag)
        assert sent.user.endswith(ask)
        assert "[Pasal 99]\n" not in sent.user.split("</answer>")[1]
    first = new[0][2].user
    # Pasal 57 ayat (3) refers to ayat (2); the answer's other citation is Pasal 60
    assert "<referenced>\n[Pasal 57 ayat 2]\nSanksi administratif" in first
    assert "<other_cited>\n[Pasal 60]\nLembaga" in first
    assert first.index("</referenced>") < first.index("<other_cited>")
    second = new[1][2].user
    # Pasal 60 refers to Pasal 58 ayat (2); Pasal 57 ayat (3) is shown as the other citation
    assert "<referenced>\n[Pasal 58 ayat 2]\n" in second
    assert "<other_cited>\n[Pasal 57 ayat 3]\n" in second


def test_nothing_is_added_for_a_lone_citation_without_references_or_shown_twice() -> None:
    (one,) = requests_for("Consent can be withdrawn [Pasal 9].")
    assert "<referenced>" not in one[2].user
    assert "<other_cited>" not in one[2].user
    # Pasal 22 ayat (5) refers to ayat (1) and (4); ayat (1) is cited, so only (4) is referenced
    sent = requests_for("Void [Pasal 22 ayat 5], in writing [Pasal 22 ayat 1].")[0][2].user
    assert "<referenced>\n[Pasal 22 ayat 4]\n" in sent
    assert "[Pasal 22 ayat 1]" not in sent.split("<referenced>")[1].split("</referenced>")[0]
    # a whole article cited covers its clauses: none of them is referenced again
    whole = requests_for("Void [Pasal 22 ayat 5], see [Pasal 22].")[0][2].user
    assert "<referenced>" not in whole
    assert requests_for(generate.REFUSAL["en"]) == []


def test_check_reads_s24os_reply_shape(tmp_path: Path) -> None:
    reply = json.dumps({"reason": "Pasal 9 is about withdrawal.", "verdict": "supported"})
    provider = support_s24s.isolate(Replying([reply]))
    judge = Judge(provider, params=GenerationParams(temperature=0.0), cache=ResponseCache(tmp_path))
    out = asyncio.run(support_s24s.check(judge, "q", "Yes [Pasal 9]. [Pasal 99]", LAW))
    first, second = out["citations"]
    assert (first["verdict"], first["by"], first["replies"]) == ("supported", "judge", [reply])
    assert (second["verdict"], second["by"]) == ("not_supported", "check")
    assert out["flag"] == "not_supported"
    provider = support_s24s.isolate(Replying([None, None, None]))
    dead = Judge(provider, params=GenerationParams(), cache=ResponseCache(tmp_path / "b"))
    with pytest.raises(RuntimeError, match="judge request failed"):
        asyncio.run(support_s24s.check(dead, "q", "Yes [Pasal 9].", LAW))


def test_the_shown_summary_needs_the_original_arms_first(
    arm: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    arm("shown")
    out, other = tmp_path / "shown", tmp_path / "original"
    head = "c" * 40
    for folder in (out, other):
        folder.mkdir()
        body = {
            "head": head,
            "answers": [item("a", "no-gold", False, "not_supported")],
            "largest prompt of one request (tokens)": 900,
        }
        (folder / "answers.json").write_text(json.dumps(body), encoding="utf-8")
    monkeypatch.setitem(cs.STUDIES["s24s"], "OUT", out)
    monkeypatch.setitem(cs.STUDIES["s24s-original"], "OUT", other)
    steps: list[list[str]] = []

    def fake_main(argv: list[str]) -> int:
        steps.append(argv)
        cs.write(cs.OUT / "summary.json", {"verdict": "v"})
        return 0

    changed = {"code": 0}

    def fake_git(*args: str) -> subprocess.CompletedProcess[str]:
        # only the study's own code check sees a change; `committed` (also a diff) never does
        study_diff = args[:4] == ("diff", "--quiet", head, "--")
        return subprocess.CompletedProcess(args, changed["code"] if study_diff else 0, "", "")

    monkeypatch.setattr(cs, "main", fake_main)
    monkeypatch.setattr(cs, "git", fake_git)
    assert s.main(["summary"]) == 1  # the original arm has no summary yet
    assert s.main(["summary", "--arm", "original"]) == 0
    assert s.main(["summary"]) == 0
    assert steps == [["summary", "--study", "s24s-original"], ["summary", "--study", "s24s"]]
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    pairs = summary["s24s"]["against S24o's check, the same answers"]
    assert pairs["catch set, caught"]["both"] == 1
    changed["code"] = 1
    assert (s.not_summarizable("shown") or "").startswith("this study's code changed")
    assert s.main(["summary"]) == 1  # this study's code changed since the run


@pytest.mark.parametrize("path", sorted(DEV.glob("v*.json")), ids=lambda p: p.stem)
def test_each_dev_record_is_its_version_and_what_the_code_makes_of_it(path: Path, arm: Any) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["system"] == support_s24s.VERSIONS[data["version"]]
    assert data["version sha256"] == s.version_sha256(data["version"])
    sizes = data["dev sets"]
    assert sizes == {k: len(v) for k, v in s.dev_items().items()}
    made = s.dev_record(data["version"], data, sizes)
    assert (made["pooled"], made["by dev set"]) == (data["pooled"], data["by dev set"])


def test_plan_gives_the_registered_counts_and_both_prompt_hashes(
    arm: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    # docs/prereg-s24s-what-the-judge-is-shown.md, Part 2; a change is an amendment
    assert s.main(["plan"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "distinct answers": 426,
        "refusals (not checked)": 87,
        "answers without a bracketed citation": 30,
        "citations": 528,
        "citations of a clause the law doesn't have (no request)": 16,
        "range citations": 0,
        "catch set": 45,
        "catch set by tier": {"no-gold": 45, "unanswerable": 0},
        "catch set, distinct questions": 22,
        "fully correct answers": 190,
        "fully correct, distinct questions": 78,
        "every citation valid, no gold article cited": [],
        "prompts sha256, shown": cs.STUDIES["s24s"]["PROMPTS_SHA256"],
        "prompts sha256, original": cs.STUDIES["s24s-original"]["PROMPTS_SHA256"],
        "requests with <referenced>": 135,
        "requests with <other_cited>": 323,
        "frozen version": "v1",
        "its sha256": "e6e2a0a71675c9d3b6415187f516e5fe4acc07d02603fcbf4684523ed4927eed",
    }
    assert cs.STUDIES["s24s"]["PROMPTS_SHA256"].startswith("97dcb137")
    assert cs.STUDIES["s24s-original"]["PROMPTS_SHA256"].startswith("ef7d6c8e")
    # the fresh answers were made from S24p's prompts, byte for byte
    for name in cs.STUDIES["s24s"]["FILES"]:
        data = json.loads((cs.RESULTS / name).read_text(encoding="utf-8"))
        assert data["prompts sha256"] == s.na.prompts_sha256(s.na.suite()[0])
        assert data["prompts sha256"].startswith("1b030262")


def test_the_rule_in_counts_at_45_and_190(arm: Any) -> None:
    arm("shown")
    # Part 2: fit at 34 or more of 45 and at most 19 of 190; misses at 19 or fewer caught
    assert cs.verdict(34, 19, 190, 0.0, False, of=45) == "fit as a screen"
    assert cs.verdict(34, 20, 190, 0.0, False, of=45) == (
        "catches, but flags too many correct answers"
    )
    assert cs.verdict(33, 0, 190, 0.0, False, of=45) == "partial"
    assert cs.verdict(20, 0, 190, 0.0, False, of=45) == "partial"
    assert cs.verdict(19, 0, 190, 0.0, False, of=45) == "misses"


@pytest.mark.parametrize("which", ["original", "shown"])
def test_the_published_s24s_summaries_are_what_the_code_makes_of_their_answers(
    which: str, arm: Any
) -> None:
    arm(which)
    data = json.loads((cs.OUT / "answers.json").read_text(encoding="utf-8"))
    made = cs.summarize(data["answers"], data["largest prompt of one request (tokens)"])
    if which == "shown":
        other = cs.STUDIES["s24s-original"]["OUT"] / "answers.json"
        original = json.loads(other.read_text(encoding="utf-8"))["answers"]
        pairs = s.s24r.paired(data["answers"], original, ("shown only", "original only"))
        made["s24s"] = {"against S24o's check, the same answers": pairs}
    text = json.dumps(made, ensure_ascii=False, indent=1) + "\n"  # as cs.write writes it
    assert text == (cs.OUT / "summary.json").read_text(encoding="utf-8")
    assert made["verdict"] == "catches, but flags too many correct answers"
    assert made["primary"]["caught"] == "41 of 45"
    flagged = {"shown": "32 of 190", "original": "27 of 190"}[which]
    assert made["primary"]["fully correct answers flagged not supported"] == flagged
