"""S24r: S24o's check with a revised question to the judge (`pdp_rag_eval.support_s24r`: is
the cited clause about what the question asks, and does it support the statement?), developed
on S24p's answers and tested on fresh ones. The rule is docs/prereg-s24r-revised-question.md.

    uv run python scripts/citation_support_s24r.py dev v1        # a prompt version, S24p's answers
    uv run python scripts/citation_support_s24r.py generate      # the fresh answers (3 models)
    uv run python scripts/citation_support_s24r.py plan          # counts and both prompt hashes
    uv run python scripts/citation_support_s24r.py run           # the revised question (primary)
    uv run python scripts/citation_support_s24r.py run --arm original   # S24o's (secondary)
    uv run python scripts/citation_support_s24r.py summary --arm original
    uv run python scripts/citation_support_s24r.py summary       # + the paired comparison

Every step that calls a model needs a private server: OLLAMA_HOST=127.0.0.1:11435
LLAMA_ARG_CACHE_RAM=0 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=... ollama serve.

S24o's and S24p's code (scripts/citation_support.py, src/pdp_rag_eval/support.py) and
S24p's answer script (scripts/new_answers.py) are used, not edited: this file adds two studies
to citation_support.py in memory, points new_answers.py at its own folder and cache, and, for
the revised arm, gives citation_support.py the revised check module in place of support.py.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

from evalkit.cache import ResponseCache
from evalkit.judge.core import Judge
from evalkit.providers import make_provider
from evalkit.providers.base import GenerationParams

sys.path.insert(0, str(Path(__file__).resolve().parent))
import citation_support as cs
import new_answers as na
from citation_support_s24q import mcnemar

from pdp_rag_eval import cli, support, support_s24r

HERE = "scripts/citation_support_s24r.py"
MODULE = "src/pdp_rag_eval/support_s24r.py"
GENERATORS = ("ollama:llama3.2:3b", "ollama:qwen2.5:3b", "ollama:gemma3:4b")
ANSWERS = "new-answers-s24r"
DEV = cs.RESULTS / "citation-support-s24r-dev"

na.OUT = cs.RESULTS / ANSWERS
na.CACHE = cs.ROOT / "data/cache/s24r-answers"

_test = cs.STUDIES["s24p"] | {
    "FILES": tuple(f"{ANSWERS}/{na.name(m)}.json" for m in GENERATORS),
    "PREREG": cs.ROOT / "docs/prereg-s24r-revised-question.md",
    # S24p's integers as shares (fit at 17 of 23 or more, misses at 10 of 23 or fewer), exact;
    # citation_support.verdict compares caught x 15 with these x the catch set's size
    "CATCH_FIT": Fraction(17 * 15, 23),
    "CATCH_MISS": Fraction(10 * 15, 23),
    "INPUTS": (
        *cs.INPUTS,
        HERE,
        MODULE,
        "scripts/new_answers.py",
        "scripts/citation_support_s24q.py",
    ),
}
cs.STUDIES["s24r"] = _test | {
    "NAME": "S24r",
    "OUT": cs.RESULTS / "citation-support-s24r",
    "CACHE": cs.ROOT / "data/cache/s24r",
    # `plan` on the pushed fresh answers (prereg Part 2)
    "PROMPTS_SHA256": "8c50e3106feeb35561bee7f2976757b559280d36d6dc3aedd4f1eb79c3f513ea",
}
cs.STUDIES["s24r-original"] = _test | {
    "NAME": "S24r (S24o's question)",
    "OUT": cs.RESULTS / "citation-support-s24r-original",
    "CACHE": cs.ROOT / "data/cache/s24r-original",
    "PROMPTS_SHA256": "0927ca6bf5e61520261e89ce0b956aa1e2f73f6b36b8f11aa31dc6eaa262e492",
}
ARMS = {"revised": "s24r", "original": "s24r-original"}


def use(arm: str) -> None:
    """An arm's study settings, and the check module citation_support.py runs."""
    cs.use(ARMS[arm])
    cs.support = support_s24r if arm == "revised" else support


def version_sha256(version: str) -> str:
    """The hash of a prompt version's own text (system prompt and closing request)."""
    return hashlib.sha256(json.dumps(support_s24r.VERSIONS[version]).encode()).hexdigest()


def paired(
    revised: Sequence[Mapping[str, Any]],
    original: Sequence[Mapping[str, Any]],
    names: tuple[str, str] = ("revised only", "original only"),
) -> dict[str, Any]:
    """Each answer's catch and flag under two runs of the same answers (S24q's table)."""

    def key(a: Mapping[str, Any]) -> tuple[Any, ...]:
        read = (a["catch"], a["fully_correct"], tuple(a["wrong_citations"]))
        return (a["id"], a["answer"], tuple(a["files"]), *read)

    old = {key(a): a for a in original}
    if sorted(old) != sorted(map(key, revised)):
        raise ValueError("the two runs don't hold the same answers")

    def table(group: list[Mapping[str, Any]], hit: Any) -> dict[str, Any]:
        both = sum(hit(a) and hit(old[key(a)]) for a in group)
        new = sum(hit(a) and not hit(old[key(a)]) for a in group)
        lost = sum(hit(old[key(a)]) and not hit(a) for a in group)
        return {
            "both": both,
            names[0]: new,
            names[1]: lost,
            "neither": len(group) - both - new - lost,
            "exact McNemar p": round(mcnemar(new, lost), 4),
        }

    return {
        "catch set, caught": table([a for a in revised if a["catch"] in cs.PRIMARY], cs.caught),
        "fully correct, flagged": table(
            [a for a in revised if a["fully_correct"]], lambda a: a["flag"] == "not_supported"
        ),
    }


async def judge_all(items: Sequence[dict[str, Any]], version: str) -> dict[str, Any]:
    """A development run: one prompt version on S24p's answers, cached per version."""
    asked, pasals, sizes = cs.questions(), cs.load_law(), []
    cli._unload(cs.JUDGE, cs.BASE_URL)  # a fresh load (Conventions: temperature 0 drift)
    provider = support.isolate(make_provider(cs.JUDGE, base_url=cs.BASE_URL), sizes)
    params = GenerationParams(temperature=0.0, seed=0, max_tokens=cs.MAX_TOKENS)
    cache = ResponseCache(cs.ROOT / "data/cache/s24r-dev" / version)
    out = []
    try:
        async with provider:
            await provider.preflight()
            judge = Judge(provider, params=params, concurrency=1, cache=cache)
            for n, a in enumerate(items, 1):
                q = asked[a["id"]]
                out.append(a | await support_s24r.check(judge, q, a["answer"], pasals, version))
                print(f"{n}/{len(items)}", flush=True)
    finally:
        cli._unload(cs.JUDGE, cs.BASE_URL)
    return {"answers": out, "largest prompt of one request (tokens)": max(sizes, default=0)}


def dev(version: str) -> dict[str, Any]:
    """A prompt version's numbers on the development set (in sample: S24p's answers, read)."""
    cs.use("s24p")
    items = list(cs.answers())
    s24p = json.loads((cs.STUDIES["s24p"]["OUT"] / "answers.json").read_text(encoding="utf-8"))
    started = cs.now()
    done = asyncio.run(judge_all(items, version))
    largest = done["largest prompt of one request (tokens)"]
    summary = cs.summarize(done["answers"], largest)
    system, ask = support_s24r.VERSIONS[version]
    record = {
        "version": version,
        "in sample": "S24p's 312 answers, read before (docs/prereg-s24p-new-answers.md)",
        "judge": cs.JUDGE,
        "server": cs.build(cs.server()),
        "started": started,
        "finished": cs.now(),
        "version sha256": version_sha256(version),
        "system": system,
        "request": ask,
        "primary": summary["primary"],
        "verdict by S24p's rule": summary["verdict"],
        "run": summary["run"],
        "caught by tier": summary["secondary"]["caught by tier"],
        "by file (first seen)": summary["secondary"]["by file (first seen)"],
        "against S24p's run (S24o's question, the same judge)": paired(
            done["answers"], s24p["answers"], ("this version only", "S24o's question only")
        ),
        "answers": done["answers"],
    }
    cs.write(DEV / f"{version}.json", record)
    return {k: record[k] for k in ("version", "primary", "verdict by S24p's rule", "run")}


def not_summarizable(arm: str) -> str | None:
    """Why the revised arm's `summary` may not run, beyond citation_support's own refusals:
    this study's code differs from the run's commit (the working tree, so an uncommitted edit
    counts), or the original arm hasn't been summarised from a final run."""
    path = cs.OUT / "answers.json"
    if not path.exists():
        return None  # cs.main refuses on its own
    head = json.loads(path.read_text(encoding="utf-8")).get("head")
    if not cs.is_hash(head):
        return None  # cs.main refuses on its own
    code = (HERE, MODULE, "scripts/citation_support_s24q.py")
    if cs.git("diff", "--quiet", head, "--", *code).returncode:
        return f"this study's code changed since the run ({', '.join(code)})"
    other = cs.STUDIES[ARMS["original"]]["OUT"] / "summary.json"
    if arm == "revised" and not (other.exists() and cs.committed(other)):
        return "summarise the original arm first (summary --arm original), and commit it"
    return None


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    p.add_argument("step", choices=("dev", "generate", "plan", "run", "summary"))
    p.add_argument("version", nargs="?", help="dev: a prompt version (support_s24r.VERSIONS)")
    p.add_argument("--arm", choices=tuple(ARMS), default="revised")
    args = p.parse_args(argv)
    if args.step == "dev":
        if args.version not in support_s24r.VERSIONS:
            p.error(f"dev needs a version: {', '.join(support_s24r.VERSIONS)}")
        print(json.dumps(dev(args.version), indent=2))
        return 0
    if args.step == "generate":
        return na.main(["generate", *GENERATORS])
    if args.step == "plan":
        plans, hashes = {}, {}
        for arm in ARMS:
            use(arm)
            plans[arm] = cs.plan(list(cs.answers()))
            hashes[f"prompts sha256, {arm}"] = plans[arm].pop("prompts sha256")
        if plans["revised"] != plans["original"]:
            raise SystemExit("the two arms read the answers differently")
        v = support_s24r.FROZEN
        frozen = {"frozen version": v, "its sha256": version_sha256(v)}
        print(json.dumps(plans["revised"] | hashes | frozen, indent=2))
        return 0
    use(args.arm)
    if args.step == "summary" and (why := not_summarizable(args.arm)):
        print(f"refused: {why}", file=sys.stderr)
        return 1
    done = cs.main([args.step, "--study", ARMS[args.arm]])
    if args.step != "summary" or done or args.arm != "revised":
        return done
    revised = json.loads((cs.OUT / "answers.json").read_text(encoding="utf-8"))["answers"]
    other = cs.STUDIES[ARMS["original"]]["OUT"] / "answers.json"
    original = json.loads(other.read_text(encoding="utf-8"))["answers"]
    summary = json.loads((cs.OUT / "summary.json").read_text(encoding="utf-8"))
    summary["s24r"] = {"against S24o's question, the same answers": paired(revised, original)}
    cs.write(cs.OUT / "summary.json", summary)
    print(json.dumps(summary["s24r"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
