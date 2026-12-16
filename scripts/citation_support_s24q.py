"""S24q: S24p's check, inputs and rule unchanged, with one change: the judge is gemma3:12b in
place of qwen2.5:14b-8k. Is S24p's shortfall the judge's? The rule is
docs/prereg-s24q-gemma-judge.md.

    uv run python scripts/citation_support_s24q.py plan      # S24p's counts and prompt hash
    # a private server: OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0
    # OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=... ollama serve; then
    uv run python scripts/citation_support_s24q.py run       # -> docs/results/citation-support-s24q
    uv run python scripts/citation_support_s24q.py summary   # the summary again, no model

S24o's and S24p's code is scripts/citation_support.py, left as it is: this file adds a study to
it in memory and runs its steps. Editing that file would make S24p's `summary` refuse (its
guard: the check's code may not change after a run), so S24q's own parts live here.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from math import comb
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import citation_support as cs

HERE = "scripts/citation_support_s24q.py"
GEMMA = "new-answers/gemma3-12b.json"  # the judge's own answers (self-judging)
S24P = "docs/results/citation-support-s24p/answers.json"  # qwen2.5:14b-8k's verdicts

cs.STUDIES["s24q"] = cs.STUDIES["s24p"] | {
    "NAME": "S24q",
    "OUT": cs.RESULTS / "citation-support-s24q",
    "PREREG": cs.ROOT / "docs/prereg-s24q-gemma-judge.md",
    "CACHE": cs.ROOT / "data/cache/s24q",
    "JUDGE": "ollama:gemma3:12b",
    # the sha256 of E:\ollama\models\manifests-v2\ollama.com\library\gemma3\12b, which is
    # what /api/tags reports (checked on qwen2.5:14b-8k's manifest: af304f5c..., S24o's)
    "SAME_SERVER_AS": "ollama 0.40.18 judge "
    "b92b218582c521ba287f38f1d6057dcd3c6cbff036f13cac97b5d861f5e58ec3",
    # the context gemma3:12b ran with on this server in S24p (VRAM-based default, its log)
    "NUM_CTX": 4096,
    "MAX_COMMIT_GIB": 20.0,  # gemma3:12b adds ~11-19 GB; the commit limit is ~40 GB
    "INPUTS": (*cs.INPUTS, HERE, S24P),
}


def mcnemar(only_a: int, only_b: int) -> float:
    """Exact two-sided McNemar p from the two discordant counts."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(only_a, only_b) + 1)) / 2**n)


def paired(
    items: Sequence[Mapping[str, Any]], before: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """Each answer's catch (catch set) and flag (fully correct) under S24p's judge and this
    one. The two runs must hold the same answers, read the same way."""

    def key(a: Mapping[str, Any]) -> tuple[Any, ...]:
        read = (a["catch"], a["fully_correct"], tuple(a["wrong_citations"]))
        return (a["id"], a["answer"], tuple(a["files"]), *read)

    old = {key(a): a for a in before}
    if sorted(old) != sorted(map(key, items)):
        raise ValueError("S24p's answers.json doesn't hold the same answers")

    def table(group: list[Mapping[str, Any]], hit: Any) -> dict[str, Any]:
        both = sum(hit(a) and hit(old[key(a)]) for a in group)
        new = sum(hit(a) and not hit(old[key(a)]) for a in group)
        lost = sum(hit(old[key(a)]) and not hit(a) for a in group)
        return {
            "both": both,
            "gemma3:12b only": new,
            "qwen2.5:14b-8k only": lost,
            "neither": len(group) - both - new - lost,
            "exact McNemar p": round(mcnemar(new, lost), 4),
        }

    return {
        "catch set, caught": table([a for a in items if a["catch"] in cs.PRIMARY], cs.caught),
        "fully correct, flagged": table(
            [a for a in items if a["fully_correct"]], lambda a: a["flag"] == "not_supported"
        ),
    }


def extra(
    items: Sequence[dict[str, Any]], largest: int, before: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """S24q's registered secondaries (prereg, "Secondary analyses"). A subset's verdict uses
    the whole run's error rate and context check, so it can't be "uninterpretable" alone."""
    judged = [c for a in items for c in a["citations"] if c["by"] == "judge"]
    error_rate = sum(c["verdict"] == "error" for c in judged) / len(judged) if judged else 0.0
    too_long = largest + cs.MAX_TOKENS > cs.NUM_CTX

    def rule(group: Sequence[dict[str, Any]]) -> dict[str, Any]:
        catch = [a for a in group if a["catch"] in cs.PRIMARY]
        correct = [a for a in group if a["fully_correct"]]
        flagged = sum(a["flag"] == "not_supported" for a in correct)
        n = sum(map(cs.caught, catch))
        return {
            "primary": cs.summarize(group, largest)["primary"],
            "verdict": cs.verdict(n, flagged, len(correct), error_rate, too_long, of=len(catch)),
        }

    return {
        "without gemma3:12b's answers": rule([a for a in items if GEMMA not in a["files"]]),
        "gemma3:12b's answers only": rule([a for a in items if GEMMA in a["files"]]),
        "against S24p's judge, the same answers": paired(items, before),
    }


def not_summarizable() -> str | None:
    """Why `summary` may not run, beyond citation_support's own refusals: the code or S24p's
    verdicts differ from the run's commit (against the working tree, so an uncommitted edit
    counts), or S24p's file doesn't hold the same answers. Checked before anything is
    written."""
    path = cs.STUDIES["s24q"]["OUT"] / "answers.json"
    if not path.exists():
        return None  # cs.main refuses on its own
    data = json.loads(path.read_text(encoding="utf-8"))
    head = data.get("head")
    if not cs.is_hash(head):
        return None  # cs.main refuses on its own
    code = (HERE, S24P, "scripts/citation_support.py", "src/pdp_rag_eval/support.py")
    if cs.git("diff", "--quiet", head, "--", *code).returncode:
        return f"the code or S24p's verdicts changed since the run ({', '.join(code)})"
    try:
        paired(data["answers"], before())
    except ValueError as exc:
        return str(exc)
    return None


def before() -> list[dict[str, Any]]:
    answers: list[dict[str, Any]] = json.loads((cs.ROOT / S24P).read_text(encoding="utf-8"))[
        "answers"
    ]
    return answers


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    p.add_argument("step", choices=("plan", "run", "summary"))
    step = p.parse_args(argv).step
    if step == "summary" and (why := not_summarizable()):
        print(f"refused: {why}", file=sys.stderr)
        return 1
    done = cs.main([step, "--study", "s24q"])
    if step != "summary" or done:
        return done
    data = json.loads((cs.OUT / "answers.json").read_text(encoding="utf-8"))
    summary = json.loads((cs.OUT / "summary.json").read_text(encoding="utf-8"))
    largest = data["largest prompt of one request (tokens)"]
    summary["s24q"] = extra(data["answers"], largest, before())
    cs.write(cs.OUT / "summary.json", summary)
    print(json.dumps(summary["s24q"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
