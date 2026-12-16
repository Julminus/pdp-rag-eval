"""S24o: a check of what an answer says. For every saved answer in FILES, does each cited
clause support what the answer says where it cites it (`pdp_rag_eval.support`, one judge
request per citation)? The rule is docs/prereg-s24o-citation-support.md; `run` refuses to
start unless the registered inputs are committed unchanged and pushed, the prompts it would
send hash to PROMPTS_SHA256, the reply cache is empty and committed memory is low enough.

    uv run python scripts/citation_support.py plan      # counts and the prompt hash, no model
    # a private server: OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0
    # OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=... ollama serve; then
    uv run python scripts/citation_support.py run       # -> docs/results/citation-support/
    uv run python scripts/citation_support.py summary   # the summary again, no model

S24p (docs/prereg-s24p-new-answers.md) runs the same check, unchanged, on new answers nobody
has read (scripts/new_answers.py), with a catch set defined by code: every step takes
`--study s24p`, which swaps the files, the catch set, the outputs and the registered hash.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evalkit.cache import ResponseCache
from evalkit.judge.core import Judge
from evalkit.providers import make_provider
from evalkit.providers.base import GenerationParams

from pdp_rag_eval import cli, evaluate, generate, law, support

NAME = "S24o"
ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "docs/results"
OUT = RESULTS / "citation-support"
PREREG = ROOT / "docs/prereg-s24o-citation-support.md"
CACHE = ROOT / "data/cache/s24o"
LOG = "attempts.txt"  # in OUT
JUDGE = "ollama:qwen2.5:14b-8k"
BASE_URL = "http://127.0.0.1:11435"
NUM_CTX, MAX_TOKENS = 8192, 512
MAX_COMMIT_GIB = 28.0
MAX_ERROR_RATE = 0.05
# `plan`'s hash of every prompt a run sends, in order: the law's text, the questions, the
# answers and the check's code all go into it, so any change to them changes the hash.
PROMPTS_SHA256 = "0c0155abf62719c3032e31bf3146f40649186ef9a972acab1bbb0838d8f018a0"

# The saved answers it reads, in this order; an answer (question id and text) that appears
# in more than one is checked once, with the first file's recorded checks.
FILES = (
    "generation-s21.json",
    "generation-s22/structural-dense.json",
    "sentences/sentences.json",
    "heldout/default.json",
    "heldout/cited-sentences.json",
    "refusal-prompt/golden/calibrate-refusal.json",
    "refusal-prompt/heldout/calibrate-refusal.json",
)
# Everything else that shapes a prompt or a reading; `run` needs each committed unchanged.
INPUTS = (
    "scripts/citation_support.py",
    "src/pdp_rag_eval/support.py",
    "src/pdp_rag_eval/generate.py",
    "src/pdp_rag_eval/law.py",
    "src/pdp_rag_eval/corrections.json",
    "data/uu-27-2022.txt",
    "data/golden/questions.yaml",
    "data/golden/heldout.yaml",
    "data/golden/unanswerable.yaml",
    "uv.lock",
    "ollama/qwen2.5-14b-8k.Modelfile",
)

# Known wrong citations: (file, question, the wrong citation(s), tier). The catch set is the
# README's cases of a real clause cited for the wrong point. "sentence": the statement says
# something the clause doesn't. "question": the statement restates the clause (or is only
# the citation), but the clause is about another point than the question asks. "other":
# the same wrong citation repeated on the same question in another answer, ho-en-18's
# `[Pasal 10]` for definition 10 (README, S24k), and one wrong definition number the check
# can't see; reported, not in the primary, and, like the catch set, left out of the fully
# correct answers.
CATCH = (
    ("generation-s21.json", "id-17", ("Pasal 22 ayat 4",), "question"),
    ("generation-s21.json", "id-12", ("Pasal 33",), "question"),
    ("generation-s21.json", "en-29", ("Pasal 33",), "sentence"),
    ("generation-s21.json", "en-07", ("Pasal 56 ayat 1", "Pasal 55 ayat 1"), "question"),
    ("generation-s21.json", "id-25", ("Pasal 56 ayat 2",), "question"),
    ("generation-s22/structural-dense.json", "id-19", ("Pasal 33",), "sentence"),
    ("sentences/sentences.json", "en-09", ("Pasal 23",), "sentence"),
    ("heldout/default.json", "ho-id-15", ("Pasal 71 ayat 4",), "question"),
    ("heldout/cited-sentences.json", "ho-id-03", ("Pasal 13 ayat 2",), "question"),
    ("heldout/cited-sentences.json", "ho-id-11", ("Pasal 36",), "sentence"),
    ("heldout/cited-sentences.json", "ho-id-19", ("Pasal 13",), "sentence"),
    ("refusal-prompt/golden/calibrate-refusal.json", "en-09", ("Pasal 23",), "sentence"),
    ("refusal-prompt/golden/calibrate-refusal.json", "id-03", ("Pasal 2 ayat 1",), "question"),
    ("refusal-prompt/golden/calibrate-refusal.json", "id-25", ("Pasal 56 ayat 2",), "question"),
    ("refusal-prompt/heldout/calibrate-refusal.json", "ho-en-13", ("Pasal 56 ayat 2",), "question"),
    ("sentences/sentences.json", "id-12", ("Pasal 33",), "other"),
    ("sentences/sentences.json", "en-29", ("Pasal 33",), "other"),
    ("sentences/sentences.json", "id-17", ("Pasal 22 ayat 4",), "other"),
    ("sentences/sentences.json", "en-07", ("Pasal 56 ayat 1", "Pasal 56 ayat 2"), "other"),
    ("refusal-prompt/golden/calibrate-refusal.json", "id-17", ("Pasal 22 ayat 4",), "other"),
    (
        "refusal-prompt/golden/calibrate-refusal.json",
        "en-07",
        ("Pasal 56 ayat 1", "Pasal 55 ayat 1"),
        "other",
    ),
    ("heldout/default.json", "ho-en-18", ("Pasal 10",), "other"),
    ("heldout/cited-sentences.json", "ho-en-18", ("Pasal 10",), "other"),
    ("refusal-prompt/heldout/calibrate-refusal.json", "ho-id-19", ("Pasal 1",), "other"),
)
PRIMARY = ("sentence", "question")
CATCH_BY_CODE = False  # S24p: the catch set comes from `by_code`, not the table above
CATCH_FIT, CATCH_MISS = 11, 7  # of 15 (S24p: the same shares of its catch set)
MAX_FLAG_RATE = 0.10  # of the fully correct answers
MIN_CATCH, MIN_CORRECT = 0, 0  # S24p: fewer is "too few to tell"
SAME_CHECK_AS = None  # S24p: support.py must be as S24o registered it (this commit)
SAME_SERVER_AS = None  # S24p: the Ollama build and judge digest S24o ran on

# S24p: the same check on new answers; what differs from S24o, swapped in by `--study s24p`.
STUDIES: dict[str, dict[str, Any]] = {
    "s24p": {
        "NAME": "S24p",
        "OUT": RESULTS / "citation-support-s24p",
        "PREREG": ROOT / "docs/prereg-s24p-new-answers.md",
        "CACHE": ROOT / "data/cache/s24p",
        "FILES": (
            "new-answers/llama3.1-8b.json",
            "new-answers/gemma3-12b.json",
            "new-answers/sailor2-8b.json",
        ),
        "CATCH": (),
        "CATCH_BY_CODE": True,
        "PRIMARY": ("no-gold", "unanswerable"),
        "MIN_CATCH": 10,
        "MIN_CORRECT": 40,
        "SAME_CHECK_AS": "030a224",
        "SAME_SERVER_AS": "ollama 0.40.18 judge "
        "af304f5cbd06a0b1aed7ea71216aaadddd05c2028dd706a5e465873306e0dd60",
        # `plan --study s24p` on the pushed answers (prereg Part 2)
        "PROMPTS_SHA256": "f6ccc5b9bf564b55e27c040960d5ef5c0eb15590a93be7ed8873a544d3e586dd",
    }
}


def use(study: str) -> None:
    """Swap in a study's settings (S24o's are the module's own)."""
    globals().update(STUDIES.get(study, {}))


def fully_correct(row: Mapping[str, Any]) -> bool:
    """What the deterministic checks call right, as recorded: an answerable question
    answered, at least one citation, every one existing and in the context, every cited
    article gold."""
    return bool(
        row["answerable"]
        and not row["refused"]
        and row["cited"]
        and row["valid"]
        and row["grounded"]
        and row.get("gold_cited")
        and row.get("citation_precision") == 1.0
    )


def golds() -> dict[str, tuple[evaluate.Gold, ...]]:
    """Each answerable question's gold clauses (the unanswerable ones have none)."""
    pasals = list(load_law().values())
    return {
        q.id: q.gold
        for name in ("questions.yaml", "heldout.yaml")
        for q in evaluate.load_questions(ROOT / "data/golden" / name, pasals)
    }


def by_code(
    qid: str,
    answer: str,
    gold: Mapping[str, Sequence[evaluate.Gold]],
    index: Mapping[int, set[int | None]],
) -> tuple[tuple[str, ...], str | None]:
    """S24p's catch set, from the gold annotations alone (no one reads the answer): an
    answer, not a refusal, that cites at least one clause the law has, and no gold article
    (tier "no-gold"), or any clause at all for a question the law doesn't answer
    ("unanswerable"). Its wrong citations are every cited clause the law has."""
    if generate.refused(answer):
        return (), None
    cited = generate.citations(answer)[0]
    real = tuple(generate.cite(p, a) for p, a in cited if generate.exists(p, a, index))
    if qid not in gold:
        return (real, "unanswerable") if real else ((), None)
    articles = {g.pasal for g in gold[qid]}
    if real and not any(p in articles for p, _ in cited):
        return real, "no-gold"
    return (), None


def gold_clauses(
    qid: str, cites: Sequence[str], gold: Mapping[str, Sequence[evaluate.Gold]]
) -> bool:
    """Every citation is a gold clause (a bare article, or a gold entry without a clause,
    matches any clause of its article), as `pdp-rag generate` reads gold clause retrieval."""
    parsed = [c for x in cites for c in generate.citations(f"[{x}]")[0]]
    return all(
        any(g.pasal == p and (g.ayat is None or a is None or g.ayat == a) for g in gold[qid])
        for p, a in parsed
    )


def answers(results: Path = RESULTS) -> Iterator[dict[str, Any]]:
    """Every distinct saved answer of FILES, first file first, with the files it is in."""
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    tiers = {(f, q): (cites, tier) for f, q, cites, tier in CATCH}
    gold = golds() if CATCH_BY_CODE else {}
    index = generate.clause_index(list(load_law().values())) if CATCH_BY_CODE else {}
    for name in FILES:
        rows = json.loads((results / name).read_text(encoding="utf-8"))["questions"]
        for qid, row in rows.items():
            if row.get("answer") is None:
                continue
            key = (qid, row["answer"])
            if key in seen:
                seen[key]["files"].append(name)
                continue
            if CATCH_BY_CODE:
                cites, tier = by_code(qid, row["answer"], gold, index)
            else:
                cites, tier = tiers.get((name, qid), ((), None))
            seen[key] = {
                "id": qid,
                "lang": row["lang"],
                "files": [name],
                "answer": row["answer"],
                "fully_correct": fully_correct(row) and tier is None,
                "valid": row["valid"],
                "gold_cited": row.get("gold_cited"),
                "wrong_citations": list(cites),
                "catch": tier,
                **(
                    {"gold_clauses": bool(row["cited"]) and gold_clauses(qid, row["cited"], gold)}
                    if CATCH_BY_CODE and qid in gold
                    else {}
                ),
            }
    yield from seen.values()


def questions() -> dict[str, str]:
    pasals = load_law()
    golden = ROOT / "data/golden"
    out = {
        q.id: q.question
        for name in ("questions.yaml", "heldout.yaml")
        for q in evaluate.load_questions(golden / name, list(pasals.values()))
    }
    unanswerable = generate.load_unanswerable(golden / "unanswerable.yaml")
    return out | {u.id: u.question for u in unanswerable}


def load_law() -> dict[int, law.Pasal]:
    return {p.number: p for p in law.load(ROOT / "data/uu-27-2022.txt")}


def prompts_sha256(items: Sequence[dict[str, Any]]) -> str:
    """The hash of every prompt a run would send, in order."""
    asked, pasals = questions(), load_law()
    sent = [
        [p.system, p.user]
        for a in items
        for _, _, p in support.requests(asked[a["id"]], a["answer"], pasals)
        if p is not None
    ]
    return hashlib.sha256(json.dumps(sent, ensure_ascii=False).encode()).hexdigest()


def plan(items: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """What a run will send, from the saved answers alone."""
    index = generate.clause_index(list(load_law().values()))
    checked = [a for a in items if not generate.refused(a["answer"])]
    cites = [c for a in checked for c, _ in support.citing(a["answer"])]
    ranges = sum(
        1
        for a in checked
        for inside in generate.BRACKET.findall(a["answer"])
        for _, last, _ in generate.CITE.findall(inside)
        if last
    )
    known = [a for a in items if a["catch"]]
    missing = [
        f"{a['id']}: {c}"
        for a in known
        for c in a["wrong_citations"]
        if c not in {generate.cite(*x) for x, _ in support.citing(a["answer"])}
    ]
    correct = [a for a in items if a["fully_correct"]]
    no_gold = [a["id"] for a in valid_no_gold(items)]
    return {
        "distinct answers": len(items),
        "refusals (not checked)": len(items) - len(checked),
        "answers without a bracketed citation": sum(
            not support.citing(a["answer"]) for a in checked
        ),
        "citations": len(cites),
        "citations of a clause the law doesn't have (no request)": sum(
            not generate.exists(p, a, index) for p, a in cites
        ),
        "range citations": ranges,
        **({} if CATCH_BY_CODE else {"known wrong answers found": f"{len(known)} of {len(CATCH)}"}),
        "catch set": sum(a["catch"] in PRIMARY for a in known),
        **(
            {
                "catch set by tier": {t: sum(a["catch"] == t for a in known) for t in PRIMARY},
                "catch set, distinct questions": len({a["id"] for a in known}),
            }
            if CATCH_BY_CODE
            else {"known wrong citations not found in their answer": missing}
        ),
        "fully correct answers": len(correct),
        "fully correct, distinct questions": len({a["id"] for a in correct}),
        "every citation valid, no gold article cited": no_gold,
        "prompts sha256": prompts_sha256(items),
    }


def valid_no_gold(items: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Answered with citations, every one valid, none of a gold article; not a known wrong
    answer."""
    return [
        a
        for a in items
        if not a["catch"]
        and not generate.refused(a["answer"])
        and support.citing(a["answer"])
        and a["valid"]
        and a["gold_cited"] is False
    ]


def caught(item: Mapping[str, Any], unclear: bool = False) -> bool:
    """A catch: one of the answer's registered wrong citations judged not supported (or,
    for the secondary, unclear)."""
    hits = {"not_supported", "unclear"} if unclear else {"not_supported"}
    return any(
        c["cite"] in item["wrong_citations"] and c["verdict"] in hits for c in item["citations"]
    )


def verdict(
    n_caught: int, flagged: int, correct: int, error_rate: float, too_long: bool, of: int = 15
) -> str:
    """The registered decision (prereg, "The rule"); `of` is the catch set's size, and the
    thresholds are S24o's shares of 15 (11 of 15 caught, 7 of 15)."""
    if error_rate > MAX_ERROR_RATE or too_long:
        return "uninterpretable"
    if of < MIN_CATCH or correct < MIN_CORRECT:
        return "too few to tell"
    if n_caught * 15 >= CATCH_FIT * of:
        rate = flagged / correct if correct else 1.0
        return (
            "fit as a screen"
            if rate <= MAX_FLAG_RATE
            else "catches, but flags too many correct answers"
        )
    return "misses" if n_caught * 15 <= CATCH_MISS * of else "partial"


def by_file(group: Sequence[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    return [a for a in group if a["files"][0] == name]


def summarize(items: Sequence[dict[str, Any]], max_request_tokens: int) -> dict[str, Any]:
    """The rule, from the checked answers and the largest prompt any one request sent."""
    catch = [a for a in items if a["catch"] in PRIMARY]
    other = [a for a in items if a["catch"] == "other"]
    correct = [a for a in items if a["fully_correct"]]
    judged = [c for a in items for c in a["citations"] if c["by"] == "judge"]
    errors = sum(c["verdict"] == "error" for c in judged)
    error_rate = errors / len(judged) if judged else 0.0
    too_long = max_request_tokens + MAX_TOKENS > NUM_CTX
    n_caught = sum(caught(a) for a in catch)
    flagged = [a for a in correct if a["flag"] == "not_supported"]

    def flags(group: Sequence[dict[str, Any]]) -> dict[str, int]:
        return dict(Counter(a["flag"] for a in group))

    def each(group: Sequence[dict[str, Any]]) -> dict[str, list[tuple[str, str]]]:
        return {
            f"{a['files'][0]} {a['id']}": [(c["cite"], c["verdict"]) for c in a["citations"]]
            for a in group
        }

    return {
        "primary": {
            "caught": f"{n_caught} of {len(catch)}",
            "fully correct answers flagged not supported": f"{len(flagged)} of {len(correct)}",
            "flag rate": round(len(flagged) / len(correct), 3) if correct else None,
        },
        "verdict": verdict(
            n_caught, len(flagged), len(correct), error_rate, too_long, of=len(catch)
        ),
        "secondary": {
            "caught by tier": {
                t: f"{sum(caught(a) for a in catch if a['catch'] == t)} of "
                f"{sum(a['catch'] == t for a in catch)}"
                for t in PRIMARY
            },
            "caught, unclear counted": sum(caught(a, unclear=True) for a in catch),
            "catch set, distinct questions caught": (
                f"{len({a['id'] for a in catch if caught(a)})} of {len({a['id'] for a in catch})}"
            ),
            "by file (first seen)": {
                name: {
                    "caught": f"{sum(map(caught, by_file(catch, name)))} of "
                    f"{len(by_file(catch, name))}",
                    "fully correct flagged": f"{len(by_file(flagged, name))} of "
                    f"{len(by_file(correct, name))}",
                }
                for name in FILES
            },
            "other known wrong answers caught": f"{sum(caught(a) for a in other)} of {len(other)}",
            "fully correct flagged, unclear counted": sum(
                any(c["verdict"] in ("not_supported", "unclear") for c in a["citations"])
                for a in correct
            ),
            "fully correct flagged, error counted as flagged": sum(
                a["flag"] in ("not_supported", "error") for a in correct
            ),
            "fully correct flagged, distinct questions": (
                f"{len({a['id'] for a in flagged})} of {len({a['id'] for a in correct})}"
            ),
            **(
                {
                    "fully correct, every citation a gold clause: flagged": (
                        f"{sum(a.get('gold_clauses', False) for a in flagged)} of "
                        f"{sum(a.get('gold_clauses', False) for a in correct)}"
                    )
                }
                if CATCH_BY_CODE
                else {}
            ),
            "catch set, each": each(catch),
            "other known wrong answers, each": each(other),
            "flags, fully correct": flags(correct),
            "flags, every citation valid but no gold article cited": flags(valid_no_gold(items)),
            "flags, all": flags(items),
            "citation verdicts by language": {
                lang: dict(
                    Counter(
                        c["verdict"] for a in items if a["lang"] == lang for c in a["citations"]
                    )
                )
                for lang in ("id", "en")
            },
            "not supported by the check (no such clause)": sum(
                c["by"] == "check" for a in items for c in a["citations"]
            ),
            "fully correct answers flagged (for a reading against the law)": [
                {
                    "id": a["id"],
                    "file": a["files"][0],
                    "flagged": [
                        (c["cite"], c["reason"])
                        for c in a["citations"]
                        if c["verdict"] == "not_supported"
                    ],
                }
                for a in flagged
            ],
        },
        "run": {
            "judge requests (citations)": len(judged),
            "errors": errors,
            "error rate": round(error_rate, 4),
            "re-asks": sum(c["reasks"] for c in judged),
            "largest prompt of one request (tokens)": max_request_tokens,
            "a request could pass the context": too_long,
        },
    }


def git(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # never wait on a credential prompt
    try:
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False, env=env
        )
    except FileNotFoundError:
        raise SystemExit("refused: the registered run needs git") from None


def is_hash(value: object) -> bool:
    """A commit hash read from a file, safe to give git (never an option like --output=)."""
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{7,40}", value) is not None


def committed(path: Path) -> bool:
    """git tracks `path` and it is as committed at HEAD."""
    return not (
        git("ls-files", "--error-unmatch", str(path)).returncode
        or git("diff", "--quiet", "HEAD", "--", str(path)).returncode
    )


def on_origin() -> bool:
    """HEAD is on origin/main (as last fetched)."""
    return not git("merge-base", "--is-ancestor", "HEAD", "origin/main").returncode


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def log_lines(text: str) -> list[str]:
    """attempts.txt's lines without their timestamps."""
    return [line.split(" ", 1)[1] for line in text.splitlines() if " " in line]


def final(lines: Sequence[str]) -> bool:
    """A finished attempt is final unless the line right after its `finished` voids it."""
    done = [i for i, line in enumerate(lines) if line.startswith("finished")]
    if not done:
        return False
    following = lines[done[-1] + 1 : done[-1] + 2]
    return not (following and following[0].startswith("watchdog: void"))


def unexplained_crash(lines: Sequence[str]) -> bool:
    """The last attempt started and didn't finish, and no `crash: <cause>` line follows."""
    starts = [i for i, line in enumerate(lines) if line.startswith("started")]
    if not starts:
        return False
    after = lines[starts[-1] + 1 :]
    return not any(x.startswith(("finished", "crash: ")) for x in after)


def build(info: Mapping[str, Any]) -> str:
    """The Ollama build and the judge's digest, as one string for attempts.txt."""
    version = info.get("version")
    version = version.get("version") if isinstance(version, dict) else version
    return f"ollama {version} judge {info.get('judge digest')}"


def commit_gib() -> float | None:  # pragma: no cover - Windows only, read by hand
    """The PC's committed memory in GiB (Windows' "GB"); None elsewhere."""
    if sys.platform != "win32":
        return None
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong)
            for n in ("phys", "phys_free", "page", "page_free", "virtual", "virtual_free", "ext")
        ]

    s = Status()
    s.length = ctypes.sizeof(Status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
        return None
    return float(s.page - s.page_free) / 2**30


def refusals(items: Sequence[dict[str, Any]], current: str) -> list[str]:
    """Why `run` may not start, on a server whose build is `current`; empty when it may."""
    paths = [PREREG, *(ROOT / p for p in INPUTS), *(RESULTS / f for f in FILES)]
    out = [f"{rel(p)} is not committed unchanged" for p in paths if not committed(p)]
    if git("fetch", "-q", "origin", "main").returncode:
        out.append("could not fetch origin/main")
    elif not on_origin():
        out.append("HEAD is not on origin/main: push it first")
    if git("status", "--porcelain", "--untracked-files=all", "--", str(OUT)).stdout.strip():
        out.append(f"{rel(OUT)} has changes that aren't committed")
    log = rel(OUT / LOG)
    text = git("show", f"origin/main:{log}").stdout
    pushed = log_lines(text)
    # the log only grows: an edited or deleted line would lift the refusals below
    old = git("log", "--format=%H", "origin/main", "--", log).stdout.split()
    if any(not text.startswith(git("show", f"{c}:{log}").stdout) for c in old):
        out.append(f"{log} on origin/main was edited or deleted, not only appended to")
    if final(pushed):
        out.append("a finished run is final (attempts.txt on origin/main)")
    elif unexplained_crash(pushed):
        out.append("the last attempt didn't finish: push a `<time> crash: <cause>` line first")
    first = next((line for line in pushed if line.startswith("started")), None)
    if first and not first.endswith(f" on {current}"):
        out.append(f"the server is {current}, not the first attempt's")
    if SAME_SERVER_AS and current != SAME_SERVER_AS:
        out.append(f"the server is {current}, not S24o's ({SAME_SERVER_AS})")
    # a void or crashed attempt's answers may have been seen: nothing may change after it
    first_head = first.split()[2] if first else None  # "started at <head> on ..."
    if first_head and not is_hash(first_head):
        out.append("the first `started` line names no commit hash")
    elif (
        first_head and git("diff", "--quiet", first_head, "HEAD", "--", *map(str, paths)).returncode
    ):
        out.append("the registered files changed since the first attempt started")
    support_py = "src/pdp_rag_eval/support.py"
    if SAME_CHECK_AS and git("diff", "--quiet", SAME_CHECK_AS, "HEAD", "--", support_py).returncode:
        out.append(f"{support_py} changed since {SAME_CHECK_AS}: not the check S24o registered")
    if CACHE.exists() and any(CACHE.iterdir()):
        out.append(f"{rel(CACHE)} is not empty: delete it (a new attempt starts empty)")
    gib = commit_gib()
    if gib is None and sys.platform == "win32":
        out.append("committed memory could not be read")
    elif gib is not None and gib > MAX_COMMIT_GIB:
        out.append(f"committed memory {gib:.2f} GB > {MAX_COMMIT_GIB} GB")
    if prompts_sha256(items) != PROMPTS_SHA256:
        out.append("the prompts differ from the registered ones (PROMPTS_SHA256)")
    return out


def publish(message: str, *paths: Path) -> None:
    """Commit `paths` and push them, so the record is on GitHub before anything else runs."""
    names = [str(p) for p in paths]
    for args in (("add", "--", *names), ("commit", "-q", "-m", message, "--", *names)):
        done = git(*args)
        if done.returncode:
            raise SystemExit(f"stopped: git {args[0]} failed: {done.stderr.strip()}")
    for _ in range(3):  # another process may have pushed to main meanwhile
        done = git("push", "-q", "origin", "HEAD:main")
        if not done.returncode:
            return
        git("pull", "--rebase", "-q", "origin", "main")
    raise SystemExit(f"stopped: git push failed: {done.stderr.strip()}")


def server() -> dict[str, Any]:
    """The Ollama build and the judge's digest, for the record (best effort)."""
    out: dict[str, Any] = {}
    for key, path in (("version", "/api/version"), ("tags", "/api/tags")):
        try:
            with urllib.request.urlopen(BASE_URL + path, timeout=10) as r:
                out[key] = json.load(r)
        except (OSError, ValueError) as exc:
            out[key] = f"unavailable: {exc}"
    models = out.pop("tags", {})
    name = JUDGE.partition(":")[2]
    if isinstance(models, dict):
        out["judge digest"] = next(
            (m.get("digest") for m in models.get("models", []) if m.get("name") == name), None
        )
    return out


def attempt(line: str) -> None:
    """A line of the attempts log, appended."""
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / LOG).open("a", encoding="utf-8", newline="\n") as log:
        log.write(f"{now()} {line}\n")


async def run(items: Sequence[dict[str, Any]], head: str, server_build: str) -> dict[str, Any]:
    asked, pasals, sizes = questions(), load_law(), []
    provider = support.isolate(make_provider(JUDGE, base_url=BASE_URL), sizes)
    out = []
    try:
        async with provider:
            await provider.preflight()  # a server that is down or lacks the model: no attempt
            attempt(f"started at {head} on {server_build}")
            publish(f"data: {NAME} attempt started (scripts/citation_support.py run)", OUT / LOG)
            params = GenerationParams(temperature=0.0, seed=0, max_tokens=MAX_TOKENS)
            judge = Judge(provider, params=params, concurrency=1, cache=ResponseCache(CACHE))
            for n, a in enumerate(items, 1):
                result = await support.check(judge, asked[a["id"]], a["answer"], pasals)
                out.append(a | result)
                print(f"{n}/{len(items)}", flush=True)  # no verdicts until they're on GitHub
    finally:
        cli._unload(JUDGE, BASE_URL)
    return {"answers": out, "largest prompt of one request (tokens)": max(sizes, default=0)}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")  # LF: the pre-commit hook wants it


WATCHDOG = (
    "Before opening answers.json (prereg, pre-run correction), read the memory watchdog's "
    "and the server's logs for the run's window, add one line to attempts.txt "
    "(`<time> watchdog: none`, or `<time> watchdog: void: <its lines>`, the time with no "
    "spaces, e.g. 2026-12-17T01:00:00+00:00), commit and push it, then run `summary`."
)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    p.add_argument("step", choices=("plan", "run", "summary"))
    p.add_argument("--study", choices=("s24o", *STUDIES), default="s24o")
    args = p.parse_args(argv)
    step = args.step
    use(args.study)
    if step == "plan":
        print(json.dumps(plan(list(answers())), indent=2))
        return 0
    if step == "run":
        items, info = list(answers()), server()
        if why := refusals(items, build(info)):
            print("refused:\n- " + "\n- ".join(why), file=sys.stderr)
            return 1
        head = git("rev-parse", "HEAD").stdout.strip()
        meta = {"judge": JUDGE, "head": head, "server": info, "started": now()}
        checked = asyncio.run(run(items, head, build(info)))
        meta |= {"finished": now(), "files": FILES, "prompts sha256": PROMPTS_SHA256}
        write(OUT / "answers.json", meta | checked)
        attempt("finished: answers.json written")
        publish(f"data: {NAME} answers, the registered run", OUT / "answers.json", OUT / LOG)
        print(f"Done; nothing is summarised yet. {WATCHDOG}")
        return 0
    lines = log_lines((OUT / LOG).read_text(encoding="utf-8"))
    ok = lines[-2:-1] and lines[-2].startswith("finished") and lines[-1] == "watchdog: none"
    if not (ok and committed(OUT / LOG) and committed(OUT / "answers.json") and on_origin()):
        print(f"refused: {WATCHDOG} A void run gets no summary.", file=sys.stderr)
        return 1
    data = json.loads((OUT / "answers.json").read_text(encoding="utf-8"))
    code = ("scripts/citation_support.py", "src/pdp_rag_eval/support.py")
    if not is_hash(data.get("head")):
        print("refused: answers.json's head is not a commit hash", file=sys.stderr)
        return 1
    if git("diff", "--quiet", data["head"], "HEAD", "--", *code).returncode:
        print("refused: the check's code changed since the run", file=sys.stderr)
        return 1
    summary = summarize(data["answers"], data["largest prompt of one request (tokens)"])
    write(OUT / "summary.json", summary)
    print(json.dumps({k: summary[k] for k in ("primary", "verdict", "run")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
