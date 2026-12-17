"""S24s: S24o's check with more shown to the judge (`pdp_rag_eval.support_s24s`: for each
cited clause, the other clauses the same answer cites and the clauses it refers to), with S24o's
question unchanged; developed on answers already read (S24p's and S24r's) and tested on fresh
ones. The rule is docs/prereg-s24s-what-the-judge-is-shown.md.

    uv run python scripts/citation_support_s24s.py dev v1        # a version, the dev answers
    uv run python scripts/citation_support_s24s.py generate      # the fresh answers (4 models)
    uv run python scripts/citation_support_s24s.py plan          # counts and both prompt hashes
    uv run python scripts/citation_support_s24s.py run           # more shown (primary)
    uv run python scripts/citation_support_s24s.py run --arm original   # S24o's check
    uv run python scripts/citation_support_s24s.py summary --arm original
    uv run python scripts/citation_support_s24s.py summary       # + the paired comparison

Every step that calls a model needs a private server: OLLAMA_HOST=127.0.0.1:11435
LLAMA_ARG_CACHE_RAM=0 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=... ollama serve.

S24o's, S24p's and S24r's code is used, not edited: this file adds two studies to
citation_support.py in memory, points new_answers.py at its own folder and cache (in
`generate` only), and, for the primary arm, gives citation_support.py this study's check
module in place of support.py.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from evalkit.cache import ResponseCache
from evalkit.judge.core import Judge
from evalkit.providers import make_provider
from evalkit.providers.base import GenerationParams

sys.path.insert(0, str(Path(__file__).resolve().parent))
import citation_support_s24r as s24r

from pdp_rag_eval import cli, support, support_s24s

cs, na = s24r.cs, s24r.na
HERE = "scripts/citation_support_s24s.py"
MODULE = "src/pdp_rag_eval/support_s24s.py"
GENERATORS = (
    "ollama:mistral:7b",
    "ollama:aya-expanse:8b",
    "ollama:granite3.3:8b",
    "ollama:phi4-mini:3.8b",
)
ANSWERS = "new-answers-s24s"
DEV = cs.RESULTS / "citation-support-s24s-dev"
# the development answers (read before), each with S24o's question's run on them, same judge
DEV_SETS = {"s24p": "s24p", "s24r": "s24r-original"}

_test = cs.STUDIES["s24r"] | {
    "FILES": tuple(f"{ANSWERS}/{na.name(m)}.json" for m in GENERATORS),
    "PREREG": cs.ROOT / "docs/prereg-s24s-what-the-judge-is-shown.md",
    "INPUTS": (
        *cs.INPUTS,
        HERE,
        MODULE,
        "scripts/new_answers.py",
        "scripts/citation_support_s24q.py",
        "scripts/citation_support_s24r.py",
        "src/pdp_rag_eval/support_s24r.py",
    ),
}
cs.STUDIES["s24s"] = _test | {
    "NAME": "S24s",
    "OUT": cs.RESULTS / "citation-support-s24s",
    "CACHE": cs.ROOT / "data/cache/s24s",
    # `plan` on the pushed fresh answers (prereg Part 2)
    "PROMPTS_SHA256": "97dcb1371a5d25cf66b968e9136f11814dc0a7dc3432420677a991a981eef0a3",
}
cs.STUDIES["s24s-original"] = _test | {
    "NAME": "S24s (S24o's check)",
    "OUT": cs.RESULTS / "citation-support-s24s-original",
    "CACHE": cs.ROOT / "data/cache/s24s-original",
    "PROMPTS_SHA256": "ef7d6c8ecce8584be45fd679e590e0a14fdb4e461681764812f465ddb5cd59b3",
}
ARMS = {"shown": "s24s", "original": "s24s-original"}


def use(arm: str) -> None:
    """An arm's study settings, and the check module citation_support.py runs."""
    cs.use(ARMS[arm])
    cs.support = support_s24s if arm == "shown" else support


def version_sha256(version: str) -> str:
    """The hash of a version's system prompt (the closing request is S24o's)."""
    return hashlib.sha256(json.dumps(support_s24s.VERSIONS[version]).encode()).hexdigest()


def answers_dir() -> None:
    """new_answers.py writes this study's answers to its own folder and cache."""
    na.OUT = cs.RESULTS / ANSWERS
    na.CACHE = cs.ROOT / "data/cache/s24s-answers"


async def judge_all(items: Sequence[dict[str, Any]], version: str) -> dict[str, Any]:
    """A development run: one version on the dev answers, cached per version."""
    asked, pasals, sizes = cs.questions(), cs.load_law(), []
    cli._unload(cs.JUDGE, cs.BASE_URL)  # a fresh load (Conventions: temperature 0 drift)
    provider = support.isolate(make_provider(cs.JUDGE, base_url=cs.BASE_URL), sizes)
    params = GenerationParams(temperature=0.0, seed=0, max_tokens=cs.MAX_TOKENS)
    cache = ResponseCache(cs.ROOT / "data/cache/s24s-dev" / version)
    out = []
    try:
        async with provider:
            await provider.preflight()
            judge = Judge(provider, params=params, concurrency=1, cache=cache)
            for n, a in enumerate(items, 1):
                q = asked[a["id"]]
                out.append(a | await support_s24s.check(judge, q, a["answer"], pasals, version))
                print(f"{n}/{len(items)}", flush=True)
    finally:
        cli._unload(cs.JUDGE, cs.BASE_URL)
    return {"answers": out, "largest prompt of one request (tokens)": max(sizes, default=0)}


def dev_items() -> dict[str, list[dict[str, Any]]]:
    """Each dev set's answers, read as its study reads them."""
    out = {}
    for name, study in DEV_SETS.items():
        cs.use(study)
        out[name] = list(cs.answers())
    return out


def dev_record(version: str, done: dict[str, Any], sets: dict[str, int]) -> dict[str, Any]:
    """A version's numbers per dev set and pooled, from its judged answers."""
    largest = done["largest prompt of one request (tokens)"]
    rows, by_set, start = done["answers"], {}, 0
    for name, study in DEV_SETS.items():
        cs.use(study)
        part = rows[start : start + sets[name]]
        start += sets[name]
        summary = cs.summarize(part, largest)
        old = json.loads((cs.OUT / "answers.json").read_text(encoding="utf-8"))["answers"]
        by_set[name] = {
            "primary": summary["primary"],
            "verdict by S24r's rule": summary["verdict"],
            "run": summary["run"],
            "against S24o's check (same judge, same answers)": s24r.paired(
                part, old, ("this version only", "S24o's check only")
            ),
        }
    catch = sum(cs.caught(a) for a in rows if a["catch"] in cs.PRIMARY)
    size = sum(a["catch"] in cs.PRIMARY for a in rows)
    correct = [a for a in rows if a["fully_correct"]]
    flagged = sum(a["flag"] == "not_supported" for a in correct)
    return {
        "pooled": {
            "caught": f"{catch} of {size}",
            "fully correct answers flagged not supported": f"{flagged} of {len(correct)}",
        },
        "by dev set": by_set,
    }


def dev(version: str) -> dict[str, Any]:
    """A version's numbers on the dev sets (in sample: S24p's and S24r's answers, read)."""
    items = dev_items()
    started = cs.now()
    done = asyncio.run(judge_all([a for part in items.values() for a in part], version))
    record = {
        "version": version,
        "in sample": "S24p's 312 and S24r's 297 answers, read before",
        "judge": cs.JUDGE,
        "server": cs.build(cs.server()),
        "started": started,
        "finished": cs.now(),
        "version sha256": version_sha256(version),
        "system": support_s24s.VERSIONS[version],
        "dev sets": {k: len(v) for k, v in items.items()},
        **dev_record(version, done, {k: len(v) for k, v in items.items()}),
        "largest prompt of one request (tokens)": done["largest prompt of one request (tokens)"],
        "answers": done["answers"],
    }
    cs.write(DEV / f"{version}.json", record)
    return {k: record[k] for k in ("version", "pooled", "largest prompt of one request (tokens)")}


def not_summarizable(arm: str) -> str | None:
    """Why the primary arm's `summary` may not run, beyond citation_support's own refusals:
    this study's code differs from the run's commit (the working tree, so an uncommitted edit
    counts), or the original arm hasn't been summarised from a final run."""
    path = cs.OUT / "answers.json"
    if not path.exists():
        return None  # cs.main refuses on its own
    head = json.loads(path.read_text(encoding="utf-8")).get("head")
    if not cs.is_hash(head):
        return None  # cs.main refuses on its own
    code = (HERE, MODULE, "scripts/citation_support_s24r.py", "scripts/citation_support_s24q.py")
    if cs.git("diff", "--quiet", head, "--", *code).returncode:
        return f"this study's code changed since the run ({', '.join(code)})"
    other = cs.STUDIES[ARMS["original"]]["OUT"] / "summary.json"
    if arm == "shown" and not (other.exists() and cs.committed(other)):
        return "summarise the original arm first (summary --arm original), and commit it"
    return None


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    p.add_argument("step", choices=("dev", "generate", "plan", "run", "summary"))
    p.add_argument("version", nargs="?", help="dev: a version (support_s24s.VERSIONS)")
    p.add_argument("--arm", choices=tuple(ARMS), default="shown")
    args = p.parse_args(argv)
    if args.step == "dev":
        if args.version not in support_s24s.VERSIONS:
            p.error(f"dev needs a version: {', '.join(support_s24s.VERSIONS)}")
        print(json.dumps(dev(args.version), indent=2))
        return 0
    if args.step == "generate":
        answers_dir()
        return na.main(["generate", *GENERATORS])
    if args.step == "plan":
        plans, hashes = {}, {}
        for arm in ARMS:
            use(arm)
            plans[arm] = cs.plan(list(cs.answers()))
            hashes[f"prompts sha256, {arm}"] = plans[arm].pop("prompts sha256")
        if plans["shown"] != plans["original"]:
            raise SystemExit("the two arms read the answers differently")
        use("shown")
        asked, pasals = cs.questions(), cs.load_law()
        sent = [
            p.user
            for a in cs.answers()
            for _, _, p in support_s24s.requests(asked[a["id"]], a["answer"], pasals)
            if p is not None
        ]
        v = support_s24s.FROZEN
        extra = {
            "requests with <referenced>": sum("\n<referenced>\n" in u for u in sent),
            "requests with <other_cited>": sum("\n<other_cited>\n" in u for u in sent),
            "frozen version": v,
            "its sha256": version_sha256(v),
        }
        print(json.dumps(plans["shown"] | hashes | extra, indent=2))
        return 0
    use(args.arm)
    if args.step == "summary" and (why := not_summarizable(args.arm)):
        print(f"refused: {why}", file=sys.stderr)
        return 1
    done = cs.main([args.step, "--study", ARMS[args.arm]])
    if args.step != "summary" or done or args.arm != "shown":
        return done
    shown = json.loads((cs.OUT / "answers.json").read_text(encoding="utf-8"))["answers"]
    other = cs.STUDIES[ARMS["original"]]["OUT"] / "answers.json"
    original = json.loads(other.read_text(encoding="utf-8"))["answers"]
    summary = json.loads((cs.OUT / "summary.json").read_text(encoding="utf-8"))
    summary["s24s"] = {
        "against S24o's check, the same answers": s24r.paired(
            shown, original, ("shown only", "original only")
        )
    }
    cs.write(cs.OUT / "summary.json", summary)
    print(json.dumps(summary["s24s"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
