"""S24p: new answers, which nobody has read, to the 60 + 40 questions and the 10 unanswerable
ones, from generators this repository has never used, for S24o's check to read
(docs/prereg-s24p-new-answers.md).

The contexts are the ones the default setup (clause chunks, dense, k = 5, no reranker)
retrieved in saved runs (CONTEXTS), rebuilt from the law by their labels: no database or
embedder is needed, and only the generator changes. The prompt is `generate.case`'s default.
Each answer gets the deterministic checks as `pdp-rag generate` records them; no judge grades
(S24p doesn't use them).

    uv run python scripts/new_answers.py contexts                # the prompts' hash, no model
    # a private server: OLLAMA_HOST=127.0.0.1:11435 LLAMA_ARG_CACHE_RAM=0
    # OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MODELS=... ollama serve; then
    uv run python scripts/new_answers.py generate ollama:llama3.1:8b  # -> docs/results/new-answers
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
from evalkit.providers import make_provider
from evalkit.providers.base import GenerationParams
from evalkit.runner import run_suite
from evalkit.schema import Suite

from pdp_rag_eval import chunking, cli, evaluate, generate, law, store

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "docs/results"
OUT = RESULTS / "new-answers"
CACHE = ROOT / "data/cache/s24p-answers"
BASE_URL = "http://127.0.0.1:11435"
STRATEGY = "structural"
# The default setup's recorded contexts: the 60 and the 10 unanswerable (S22), the 40 (S24l's
# default arm); the 10 unanswerable are in both, and must agree.
CONTEXTS = ("generation-s22/structural-dense.json", "refusal-prompt/heldout/default.json")


def pasals() -> list[law.Pasal]:
    return law.load(ROOT / "data/uu-27-2022.txt")


def asked() -> list[tuple[str, str, str, evaluate.Question | None]]:
    """Every question: (id, language, text, the golden question or None if unanswerable)."""
    golden = ROOT / "data/golden"
    ps = pasals()
    qs = [
        q
        for n in ("questions.yaml", "heldout.yaml")
        for q in evaluate.load_questions(golden / n, ps)
    ]
    un = generate.load_unanswerable(golden / "unanswerable.yaml")
    return [(q.id, q.lang, q.question, q) for q in qs] + [
        (u.id, u.lang, u.question, None) for u in un
    ]


def contexts(results: Path = RESULTS) -> dict[str, list[str]]:
    """Each question's recorded context labels, in the order they were shown."""
    out: dict[str, list[str]] = {}
    for name in CONTEXTS:
        data = json.loads((results / name).read_text(encoding="utf-8"))
        want = {"strategy": STRATEGY, "retriever": "dense", "reranker": None, "k": 5}
        if data["retrieval"] != want or data.get("variants"):
            raise ValueError(f"{name} is not the default setup")
        for qid, row in data["questions"].items():
            if out.setdefault(qid, row["context"]) != row["context"]:
                raise ValueError(f"{qid}: the recorded contexts disagree")
    return out


def hits(labels: Sequence[str], chunks: Sequence[chunking.Chunk]) -> list[store.Hit]:
    """The clause chunks behind recorded labels (the score isn't shown to the model)."""
    by_label = {}
    for c in chunks:
        h = store.Hit(c.citation, c.pasals, c.ayat, c.text, 0.0)
        by_label[generate.label(h)] = h
    return [by_label[x] for x in labels]


def suite(results: Path = RESULTS) -> tuple[Suite, dict[str, list[store.Hit]]]:
    """The default prompt for every question, on its recorded context."""
    recorded, chunks = contexts(results), chunking.chunk(pasals(), STRATEGY)
    shown = {i: hits(recorded[i], chunks) for i, *_ in asked()}
    tag = {True: ["answerable"], False: ["unanswerable"]}
    cases = [
        generate.case(i, lang, text, shown[i], tag[q is not None]) for i, lang, text, q in asked()
    ]
    return Suite.model_validate({"name": "pdp-rag-eval", "version": "s21", "cases": cases}), shown


def prompts_sha256(s: Suite) -> str:
    sent = [[c.id, c.system, c.context, c.prompt] for c in s.cases]
    return hashlib.sha256(json.dumps(sent, ensure_ascii=False).encode()).hexdigest()


def rows(
    answers: dict[str, tuple[str | None, str | None]], shown: dict[str, list[store.Hit]]
) -> dict[str, Any]:
    """The recorded fields `pdp-rag generate` writes for each answer, without the judge's."""
    index = generate.clause_index(pasals())
    out: dict[str, Any] = {}
    for i, lang, _, q in asked():
        answer, error = answers[i]
        row: dict[str, Any] = {
            "lang": lang,
            "answerable": q is not None,
            "type": q.type if q else None,
            "context": [generate.label(h) for h in shown[i]],
            "answer": answer,
            "error": error,
        }
        if answer is not None:
            row.update(generate.check(answer, shown[i], index, q.articles if q else None))
        out[i] = row
    return out


def name(model: str) -> str:
    """`ollama:llama3.1:8b` -> `llama3.1-8b`, the file's name."""
    return model.partition(":")[2].replace(":", "-")


async def generate_all(model: str, s: Suite) -> Any:
    params = GenerationParams(temperature=0.0, seed=0, max_tokens=512)  # as `pdp-rag generate`
    try:
        async with make_provider(model, base_url=BASE_URL) as provider:
            await provider.preflight()
            return await run_suite(
                s, provider, params=params, concurrency=1, cache=ResponseCache(CACHE), out_dir=None
            )
    finally:
        cli._unload(model, BASE_URL)  # one model in memory at a time


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    p.add_argument("step", choices=("contexts", "generate"))
    p.add_argument("models", nargs="*", help="evalkit specs, e.g. ollama:llama3.1:8b")
    args = p.parse_args(argv)
    s, shown = suite()
    if args.step == "contexts":
        print(
            json.dumps({"questions": len(s.cases), "prompts sha256": prompts_sha256(s)}, indent=2)
        )
        return 0
    for model in args.models:
        run = asyncio.run(generate_all(model, s))
        failed = sorted(r.id for r in run.records if r.response is None)
        if failed:  # a partial file is never written; a re-run answers the rest from the cache
            print(f"error: {model} gave no answer for {', '.join(failed)}", file=sys.stderr)
            return 1
        report = {
            "generator": model,
            "retrieval": {"strategy": STRATEGY, "retriever": "dense", "reranker": None, "k": 5},
            "contexts from": list(CONTEXTS),
            "prompts sha256": prompts_sha256(s),
            "generation_run": run.run_id,
            "max_tokens_used": max(
                (x.input_tokens or 0) + (x.output_tokens or 0) for x in run.records
            ),
            "questions": rows({r.id: (r.response, r.error) for r in run.records}, shown),
        }
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / f"{name(model)}.json"
        path.write_text(
            json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        print(f"{model}: {len(run.records)} answers -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
