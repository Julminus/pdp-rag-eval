"""pdp-rag: the text of UU PDP into a pgvector index, and search over it."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import psycopg
from evalkit.cache import ResponseCache
from evalkit.checks.base import Status
from evalkit.judge.core import Judge, JudgeRecord, judge_suite
from evalkit.providers import make_provider
from evalkit.providers.base import (
    GenerationParams,
    Provider,
    ProviderConfigError,
    ProviderError,
)
from evalkit.runner import RunRecord, run_suite
from evalkit.schema import Suite

from pdp_rag_eval import (
    chunking,
    embed,
    evaluate,
    gate,
    generate,
    law,
    rerank,
    retrieval,
    source,
    store,
)

DEFAULT_TEXT = Path("data/uu-27-2022.txt")
DEFAULT_CACHE = Path("data/cache")
DEFAULT_GOLDEN = Path("data/golden/questions.yaml")
DEFAULT_UNANSWERABLE = Path("data/golden/unanswerable.yaml")
# The gate writes its own index, so it defaults to the tests' scratch database, never `pdp`.
GATE_DB = os.environ.get("PDP_GATE_DATABASE_URL", "postgresql://pdp:pdp@127.0.0.1:5434/pdp_test")


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "fetch":
            revid = source.save(args.out)
            print(f"wrote {args.out} from Wikisource revision {revid}")
        elif args.command == "ingest":
            pasals = law.load(args.text)
            embedder = embed.make(args.embedder, args.cache)
            store.init(args.database_url)
            for strategy in args.strategies:
                started = time.perf_counter()
                chunks = chunking.chunk(pasals, strategy)
                vectors = embedder.embed([c.text for c in chunks])
                n = store.write(chunks, vectors, embedder.name, args.database_url)
                seconds = round(time.perf_counter() - started, 2)
                words = [c.words for c in chunks]
                print(
                    json.dumps(
                        {
                            "strategy": strategy,
                            "chunks": n,
                            "max_words": max(words),
                            "seconds": seconds,
                        }
                    )
                )
        elif args.command == "evaluate":
            report = run_evaluation(args)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                body = json.dumps(report, indent=2) + "\n"
                args.out.write_text(body, encoding="utf-8", newline="\n")
            results: dict[str, dict[str, dict[str, float]]] = report["results"]  # type: ignore[assignment]
            for name, row in results.items():
                o = row["overall"]
                print(
                    f"{name:<22} hit@3 {o['hit@3']:.3f}  recall@5 {o['recall@5']:.3f}  "
                    f"mrr {o['mrr']:.3f}  ndcg@10 {o['ndcg@10']:.3f}  "
                    f"words@5 {o['context_words@5']:.0f}"
                )
        elif args.command == "generate":
            report = run_generation(args)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                body = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
                args.out.write_text(body, encoding="utf-8", newline="\n")
            groups: dict[str, dict[str, float]] = report["summary"]  # type: ignore[assignment]
            for name, s in groups.items():
                print(f"{name:<24} " + "  ".join(f"{k} {v}" for k, v in s.items()))
            used: dict[str, int] = report["max_tokens_used"]  # type: ignore[assignment]
            for name, tokens in used.items():
                # Ollama cuts a too-long prompt to fit, so a cut one lands just under the limit
                if tokens >= 0.9 * args.num_ctx:
                    print(
                        f"warning: a {name} request used about {tokens} of {args.num_ctx:,} "
                        "tokens (prompt + reply); Ollama may have cut the prompt",
                        file=sys.stderr,
                    )
            rows: dict[str, dict[str, object]] = report["questions"]  # type: ignore[assignment]
            failed = sorted(i for i, r in rows.items() if r["error"] or r.get("judge_error"))
            if failed:
                print(f"error: no answer or no grade for {', '.join(failed)}", file=sys.stderr)
                return 1
        elif args.command == "gate":
            measures, failed = run_gate(args)
            for name, value in measures.items():
                floor = args.floors.get(name)
                mark = (
                    ""
                    if floor is None
                    else (" ok" if value is not None and value >= floor else " FAIL")
                )
                print(f"{name:<22} {value}" + ("" if floor is None else f"  (floor {floor}){mark}"))
            if failed:
                print(f"error: the gate failed: {'; '.join(failed)}", file=sys.stderr)
                return 1
        elif args.command == "serve":  # pragma: no cover - runs until stopped
            import uvicorn

            from pdp_rag_eval.api import create_app

            uvicorn.run(create_app(), host=args.host, port=args.port)
        elif args.command == "search":
            embedder = embed.make(args.embedder, args.cache)
            [vector] = embedder.embed([args.query])
            hits = store.search(vector, args.strategy, embedder.name, args.k, args.database_url)
            if not hits:
                raise ValueError(f"no {args.strategy} chunks indexed: run `pdp-rag ingest`")
            for hit in hits:
                lines = hit.text.splitlines()
                body = (lines[1:2] or lines or [""])[0]  # the clause, not the header line
                print(f"{hit.score:.3f}  {hit.citation:<22} {body[:90]}")
    except (OSError, ValueError, psycopg.Error, ProviderError, ProviderConfigError) as exc:
        hint = " (is Postgres up? `make db`)" if isinstance(exc, psycopg.OperationalError) else ""
        print(f"error: {exc}{hint}", file=sys.stderr)
        return 1
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pdp-rag", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    url_help = "Postgres URL (default: $PDP_DATABASE_URL, else the compose.yaml pgvector)"
    emb_help = f"bge-m3 via Ollama (default), another Ollama model, or {embed.FakeEmbedder.name}"
    rerank_help = (
        f"rerank the top {rerank.CANDIDATES} with a cross-encoder ({rerank.MODEL}, needs the "
        f"rerank extra) or {rerank.OverlapReranker.name}"
    )

    p = sub.add_parser("fetch", help="download the law's text from Wikisource")
    p.add_argument("--out", type=Path, default=DEFAULT_TEXT)

    p = sub.add_parser("ingest", help="chunk, embed and index the law (re-runnable)")
    p.add_argument("--strategies", nargs="+", default=list(chunking.STRATEGIES))
    p.add_argument("--text", type=Path, default=DEFAULT_TEXT)
    p.add_argument("--embedder", default=embed.DEFAULT_MODEL, help=emb_help)
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--database-url", help=url_help)

    p = sub.add_parser("evaluate", help="every strategy x retriever over the golden set")
    p.add_argument("--golden", type=Path, default=DEFAULT_GOLDEN)
    p.add_argument("--strategies", nargs="+", default=list(chunking.STRATEGIES))
    p.add_argument("--retrievers", nargs="+", default=list(retrieval.RETRIEVERS))
    p.add_argument("--text", type=Path, default=DEFAULT_TEXT)
    p.add_argument("--embedder", default=embed.DEFAULT_MODEL, help=emb_help)
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--out", type=Path, help="write the full results (per question too) as JSON")
    p.add_argument("--rerank", metavar="MODEL", help=rerank_help + "; adds a reranked run of each")
    p.add_argument(
        "--bm25-weight",
        type=_weight,
        default=1.0,
        help="BM25's weight in the hybrid's fusion, dense's being 1 (0 ranks as dense)",
    )
    p.add_argument("--database-url", help=url_help)

    p = sub.add_parser("generate", help="answer the golden questions with citations, and score")
    p.add_argument("--model", default="ollama:qwen2.5:7b", help="the generator (evalkit spec)")
    p.add_argument("--judge", default="ollama:qwen2.5:14b", help="the judge (evalkit spec)")
    p.add_argument("--strategy", default="structural", choices=chunking.STRATEGIES)
    p.add_argument("--retriever", default="dense", choices=retrieval.RETRIEVERS)
    p.add_argument("-k", type=_positive, default=5, help="chunks in the context")
    p.add_argument("--rerank", metavar="MODEL", help=rerank_help)
    p.add_argument(
        "--compare",
        action="store_true",
        help="ask the model to compare the excerpts and pick the one that answers before citing it",
    )
    p.add_argument(
        "--neighbours",
        action="store_true",
        help="show each retrieved clause with the rest of its article (clause chunks only)",
    )
    p.add_argument(
        "--sentences",
        action="store_true",
        help="ask the model to answer in full sentences, not with a citation alone",
    )
    p.add_argument(
        "--cited-sentences",
        action="store_true",
        help="ask for full sentences, each ending with its bracketed citation",
    )
    p.add_argument(
        "--cite-pasal-1",
        action="store_true",
        help="ask the model to cite a definition as [Pasal 1], without its number (S24k)",
    )
    p.add_argument(
        "--calibrate-refusal",
        action="store_true",
        help="ask the model to refuse only when no excerpt addresses the question (S24l)",
    )
    p.add_argument(
        "--control-sentence",
        action="store_true",
        help="add a neutral sentence of the same word count, a placebo for prompt tests (S24l)",
    )
    p.add_argument(
        "--definition-citations",
        action="store_true",
        help="check: read a bare [Pasal N] as Pasal 1's definition N when Pasal 1 was in the "
        "context and Pasal N wasn't (S24i)",
    )
    p.add_argument(
        "--definition-clauses",
        action="store_true",
        help="check: read [Pasal 1 ayat N] as Pasal 1 when definition N's text was in the "
        "context (S24j)",
    )
    p.add_argument(
        "--num-ctx",
        type=int,
        default=4096,
        help="the models' context in tokens, for the warning (Ollama's default: 4,096; the "
        "ollama/*-8k.Modelfile variants: 8,192)",
    )
    p.add_argument("--golden", type=Path, default=DEFAULT_GOLDEN)
    p.add_argument("--unanswerable", type=Path, default=DEFAULT_UNANSWERABLE)
    p.add_argument("--text", type=Path, default=DEFAULT_TEXT)
    p.add_argument("--embedder", default=embed.DEFAULT_MODEL, help=emb_help)
    p.add_argument(
        "--cache", type=Path, default=DEFAULT_CACHE, help="embeddings, replies, reranker scores"
    )
    p.add_argument("--runs", type=Path, default=Path("runs"), help="evalkit run directories")
    p.add_argument("--out", type=Path, help="write every answer and score as JSON")
    p.add_argument("--database-url", help=url_help)

    p = sub.add_parser("gate", help="re-score the regression subset from recorded model calls")
    p.add_argument("--record", action="store_true", help="re-record with the real models first")
    p.add_argument("--model", default="ollama:qwen2.5:7b")
    p.add_argument("--judge", default="ollama:qwen2.5:14b")
    p.add_argument("--golden", type=Path, default=DEFAULT_GOLDEN)
    p.add_argument("--unanswerable", type=Path, default=DEFAULT_UNANSWERABLE)
    p.add_argument("--text", type=Path, default=DEFAULT_TEXT)
    p.add_argument("--dir", type=Path, default=gate.GATE, help="the recordings and floors")
    p.add_argument("--database-url", default=GATE_DB, help="a scratch database (default: pdp_test)")

    p = sub.add_parser("serve", help="the HTTP API (POST /ask, GET /traces, GET /health)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)

    p = sub.add_parser("search", help="the k nearest chunks to a question")
    p.add_argument("query")
    p.add_argument("--strategy", default="structural")
    p.add_argument("-k", type=_positive, default=5)
    p.add_argument("--embedder", default=embed.DEFAULT_MODEL, help=emb_help)
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--database-url", help=url_help)
    return parser


def _positive(value: str) -> int:
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, not {n}")
    return n


def _weight(value: str) -> float:
    w = float(value)
    if not 0 <= w <= 1:
        raise argparse.ArgumentTypeError(f"must be from 0 to 1, not {value}")
    return w


def run_evaluation(args: argparse.Namespace) -> dict[str, object]:
    """Scores for every strategy x retriever: overall, by language, by question type, and
    per question (its top-5 citations), so a regression can be traced to its questions."""
    pasals = law.load(args.text)
    questions = evaluate.load_questions(args.golden, pasals)
    embedder = embed.make(args.embedder, args.cache)
    reranker = rerank.make(args.rerank) if args.rerank else None
    results: dict[str, object] = {}
    by_strategy = {strategy: chunking.chunk(pasals, strategy) for strategy in args.strategies}
    for strategy, chunks in by_strategy.items():
        r = retrieval.Retriever(strategy, chunks, embedder, args.database_url, args.bm25_weight)
        for name in args.retrievers:
            for rr in [None, reranker] if reranker else [None]:
                rows, per_question = [], {}
                started = time.perf_counter()
                for q in questions:
                    hits = _retrieve(r, rr, q.question, name, 10)
                    row = evaluate.score(q, hits, clauses=strategy == "structural", pool=chunks)
                    rows.append((q, row))
                    per_question[q.id] = {"top5": [h.citation for h in hits[:5]], **row}
                seconds = time.perf_counter() - started
                groups: dict[str, list[dict[str, float]]] = {}
                for q, row in rows:
                    for g in (f"lang={q.lang}", f"type={q.type}", f"difficulty={q.difficulty}"):
                        groups.setdefault(g, []).append(row)
                results[f"{strategy}/{name}" + ("+rerank" if rr else "")] = {
                    "overall": evaluate.summarize([row for _, row in rows]),
                    **{g: evaluate.summarize(v) for g, v in sorted(groups.items())},
                    # wall time per question (dense embeddings come from the disk cache)
                    "ms_per_question": round(1000 * seconds / len(questions), 1),
                    "questions": per_question,
                }
    chance = {
        strategy: {
            f"hit@{k}": round(
                sum(evaluate.chance_hit(q, by_strategy[strategy], k) for q in questions)
                / len(questions),
                4,
            )
            for k in evaluate.KS
        }
        for strategy in args.strategies
    }
    return {
        "golden": str(args.golden).replace("\\", "/"),
        "chance": chance,
        "questions": len(questions),
        "embedder": embedder.name,
        "reranker": reranker.name if reranker else None,
        "bm25_weight": args.bm25_weight,
        "results": results,
    }


def run_gate(args: argparse.Namespace) -> tuple[dict[str, Any], list[str]]:
    """The gate's measures on its subset (from the recordings in --dir), and what failed:
    a floor, a difference from the recorded values, or a call that wasn't recorded (the
    replay never calls a model). With --record, everything is recorded afresh with the real
    models into a staging folder (bge-m3 for every vector, then every answer and grade),
    which replaces the recordings only if it is complete and no measure is below a floor."""
    if not args.record:
        return _score_gate(args, args.dir, replay=True)
    # a sibling of --dir: on the same drive, so the swap at the end is a rename
    staging = Path(tempfile.mkdtemp(prefix=".gate-staging-", dir=args.dir.parent))
    try:
        pasals = law.load(args.text)
        questions = gate.subset(evaluate.load_questions(args.golden, pasals))
        unanswerable = generate.load_unanswerable(args.unanswerable)
        texts = [c.text for c in chunking.chunk(pasals, "structural")]
        texts += [q.question for q in [*questions, *unanswerable]]
        gate.record_embeddings(
            texts, embed.make(embed.DEFAULT_MODEL), staging / gate.EMBEDDINGS.name
        )
        measures, failed = _score_gate(args, staging, replay=False)
        if not failed:  # complete, and not below a floor
            replies = args.dir / "evalkit"
            if replies.exists():
                shutil.rmtree(replies)  # an error here stops the swap: never a nested cache
            args.dir.mkdir(parents=True, exist_ok=True)
            shutil.move(staging / "evalkit", replies)
            os.replace(staging / gate.EMBEDDINGS.name, args.dir / gate.EMBEDDINGS.name)
            body = json.dumps(measures, indent=2) + "\n"
            (args.dir / gate.RECORDED.name).write_text(body, encoding="utf-8", newline="\n")
        return measures, failed
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def _score_gate(
    args: argparse.Namespace, source: Path, replay: bool
) -> tuple[dict[str, Any], list[str]]:
    """The gate's measures from the vectors and replies in `source`; floors and recorded
    values come from --dir (a recording is compared only with the floors)."""
    pasals = law.load(args.text)
    chunks = chunking.chunk(pasals, "structural")
    questions = gate.subset(evaluate.load_questions(args.golden, pasals))
    unanswerable = generate.load_unanswerable(args.unanswerable)
    embedder = gate.ReplayEmbedder(source / gate.EMBEDDINGS.name)
    store.init(args.database_url)
    store.write(chunks, embedder.embed([c.text for c in chunks]), embedder.name, args.database_url)
    r = retrieval.Retriever("structural", chunks, embedder, args.database_url)
    retrieved = evaluate.summarize(
        [evaluate.score(q, r.search(q.question, "dense", 10), True, chunks) for q in questions]
    )
    settings = argparse.Namespace(
        text=args.text,
        cache=source,  # replies from <source>/evalkit
        replay=replay,  # a reply that isn't recorded fails; no model is called
        base_url=gate.OLLAMA,  # the reply cache's keys include the host: always the same one
        runs=None,
        strategy="structural",
        retriever="dense",
        rerank=None,
        k=5,
        model=args.model,
        judge=args.judge,
        database_url=args.database_url,
    )
    report = run_generation(settings, questions, unanswerable, embedder)
    rows: dict[str, dict[str, Any]] = report["questions"]  # type: ignore[assignment]
    summary: dict[str, dict[str, Any]] = report["summary"]  # type: ignore[assignment]
    golden = [row for row in rows.values() if row["answerable"]]
    measures = {
        "hit@3": retrieved["hit@3"],
        "recall@5": retrieved["recall@5"],
        "valid_gold_citation": round(
            sum(map(generate.valid_gold_citation, golden)) / len(golden), 3
        ),
        "faithfulness": summary["answerable"]["faithfulness"],
        "language_ok": summary["answerable"]["language_ok"],
        "unanswerable_refused": summary["unanswerable"]["refused"],
    }
    floors_path = args.dir / gate.FLOORS.name
    args.floors = (
        json.loads(floors_path.read_text(encoding="utf-8")) if floors_path.exists() else {}
    )
    failed = gate.check(measures, args.floors)
    if not args.floors:
        failed.append(f"no floors in {floors_path}")
    missing = sorted(i for i, row in rows.items() if row["error"] or row.get("judge_error"))
    if missing:
        failed.append(
            f"no recorded answer or grade for {', '.join(missing)} (a prompt changed? "
            "re-record with `pdp-rag gate --record`)"
        )
    if replay:
        recorded_path = args.dir / gate.RECORDED.name
        if recorded_path.exists():
            recorded = json.loads(recorded_path.read_text(encoding="utf-8"))
            failed += gate.changed(measures, recorded)
        else:
            failed.append(f"no recorded values in {recorded_path}")
    return measures, failed


def run_generation(
    args: argparse.Namespace,
    questions: Sequence[evaluate.Question] | None = None,
    unanswerable: Sequence[generate.Unanswerable] | None = None,
    embedder: embed.Embedder | None = None,
) -> dict[str, object]:
    """Retrieve for every golden and unanswerable question, answer with the generator and
    grade with the judge (both through llm-evalkit, replies cached under --cache), then add
    the deterministic citation checks. The gate passes its own questions and embedder."""
    pasals = law.load(args.text)
    if questions is None:
        questions = evaluate.load_questions(args.golden, pasals)
    if unanswerable is None:
        unanswerable = generate.load_unanswerable(args.unanswerable)
    compare, neighbours = getattr(args, "compare", False), getattr(args, "neighbours", False)
    sentences = getattr(args, "sentences", False)
    cited = getattr(args, "cited_sentences", False)
    pasal_1 = getattr(args, "cite_pasal_1", False)
    calibrate = getattr(args, "calibrate_refusal", False)
    control = getattr(args, "control_sentence", False)
    definitions = getattr(args, "definition_citations", False)
    clauses = getattr(args, "definition_clauses", False)
    if neighbours and args.strategy != "structural":
        raise ValueError("--neighbours needs clause chunks (--strategy structural)")
    if embedder is None:
        embedder = embed.make(args.embedder, args.cache)
    chunks = chunking.chunk(pasals, args.strategy)
    r = retrieval.Retriever(args.strategy, chunks, embedder, args.database_url)
    asked: list[tuple[str, str, str, evaluate.Question | None]] = [
        (q.id, q.lang, q.question, q) for q in questions
    ] + [(u.id, u.lang, u.question, None) for u in unanswerable]
    reranker = rerank.make(args.rerank, args.cache) if args.rerank else None
    hits = {i: _retrieve(r, reranker, text, args.retriever, args.k) for i, _, text, _ in asked}
    # what the model is shown: the retrieved clauses, or with --neighbours their articles
    shown = {i: generate.with_neighbours(h, chunks) if neighbours else h for i, h in hits.items()}
    suite = Suite.model_validate(
        {
            "name": "pdp-rag-eval",
            "version": "s21",
            "cases": [
                generate.case(
                    i,
                    lang,
                    text,
                    shown[i],
                    ["answerable" if q else "unanswerable"],
                    compare,
                    sentences,
                    cited,
                    pasal_1,
                    calibrate,
                    control,
                )
                for i, lang, text, q in asked
            ],
        }
    )
    run, judged = asyncio.run(_generate_and_judge(suite, args))
    answers: dict[str, RunRecord] = {rec.id: rec for rec in run.records}
    grades: dict[str, JudgeRecord] = {rec.id: rec for rec in judged.records}
    index = generate.clause_index(pasals)
    n_definitions = generate.definition_count(pasals) if definitions else 0
    starts = generate.definition_starts(pasals) if clauses else []

    rows: dict[str, dict[str, object]] = {}

    def covered(q: evaluate.Question, hs: Sequence[store.Hit]) -> bool:
        return any(
            g.pasal in h.pasals and (g.ayat is None or h.ayat is None or h.ayat == g.ayat)
            for g in q.gold
            for h in hs
        )

    for i, lang, _, q in asked:
        rec, grade = answers[i], grades.get(i)
        row: dict[str, object] = {
            "lang": lang,
            "answerable": q is not None,
            "type": q.type if q else None,
            "context": [generate.label(h) for h in shown[i]],
            # article level, as in `evaluate`; and clause level: a gold clause itself was
            # retrieved (an article without clauses, or a window, covers all of its text)
            "gold_article_retrieved": any(set(h.pasals) & q.articles for h in hits[i])
            if q
            else None,
            "gold_clause_retrieved": covered(q, hits[i]) if q else None,
            # with --neighbours the model sees more than was retrieved
            **({"gold_clause_shown": covered(q, shown[i]) if q else None} if neighbours else {}),
            "answer": rec.response,
            "error": rec.error,
        }
        if rec.response is not None:
            gold = q.articles if q else None
            row.update(generate.check(rec.response, shown[i], index, gold, n_definitions, starts))
        if grade is not None:
            row["language_check"] = grade.check_status.value
            row["judge"] = {d.value: s for d, s in grade.scores.items()} if grade.ok else None
            # the modes evalkit counts (the checks', then the judge's for the rest), and
            # everything the judge itself named
            row["failure_modes"] = [m.value for m in grade.failure_modes]
            row["judge_failure_modes"] = [m.value for m in grade.judge_failure_modes]
            row["judge_error"] = grade.error
        rows[i] = row

    def pick(**want: object) -> list[dict[str, object]]:
        return [r for r in rows.values() if all(r.get(k) == v for k, v in want.items())]

    in_context = "gold_clause_shown" if neighbours else "gold_clause_retrieved"
    summary = {
        "answerable": _summarize(pick(answerable=True)),
        "answerable, gold clause in context": _summarize(
            pick(answerable=True, **{in_context: True})
        ),
        "answerable, gold clause not in context": _summarize(
            pick(answerable=True, **{in_context: False})
        ),
        "answerable, id": _summarize(pick(answerable=True, lang="id")),
        "answerable, en": _summarize(pick(answerable=True, lang="en")),
        "unanswerable": _summarize(pick(answerable=False)),
    }
    flags = (
        ("compare", compare),
        ("neighbours", neighbours),
        ("sentences", sentences),
        ("cited-sentences", cited),
        ("cite-pasal-1", pasal_1),
        ("calibrate-refusal", calibrate),
        ("control-sentence", control),
        ("definition-citations", definitions),
        ("definition-clauses", clauses),
    )
    variants = [name for name, on in flags if on]
    return {
        **({"variants": variants} if variants else {}),  # absent by default, as before
        "generator": args.model,
        "judge": args.judge,
        "retrieval": {
            "strategy": args.strategy,
            "retriever": args.retriever,
            "reranker": reranker.name if reranker else None,
            "k": args.k,
        },
        "embedder": embedder.name,
        "generation_run": run.run_id,
        "judge_run": judged.run_id,
        # Ollama serves these models with a 4,096-token context and cuts longer prompts
        # silently; the largest prompt + reply of each run shows how close it came. A
        # generator record counts its one successful request; a judge record adds up every
        # reply it got (a re-ask is a second, longer request), so this is their mean, which
        # understates the re-ask itself.
        "max_tokens_used": {
            "generator": max((x.input_tokens or 0) + (x.output_tokens or 0) for x in run.records),
            "judge": max(
                ((x.input_tokens or 0) + (x.output_tokens or 0)) // max(len(x.replies), 1)
                for x in judged.records
            ),
        },
        "summary": summary,
        "questions": rows,
    }


def _retrieve(
    r: retrieval.Retriever, reranker: rerank.Reranker | None, query: str, name: str, k: int
) -> list[store.Hit]:
    if reranker is None:
        return r.search(query, name, k)
    return rerank.rerank(reranker, query, r.search(query, name, max(k, rerank.CANDIDATES)), k)


def _provider(spec: str, args: argparse.Namespace) -> Provider:
    base_url = getattr(args, "base_url", None)
    provider = make_provider(spec, base_url=base_url) if base_url else make_provider(spec)
    if getattr(args, "replay", False):
        provider.generate = _not_recorded  # type: ignore[method-assign]
    return provider


async def _not_recorded(prompt: Any, params: Any) -> Any:
    raise ProviderError("not recorded (replay only)", retryable=False)


async def _generate_and_judge(suite: Suite, args: argparse.Namespace) -> tuple[Any, Any]:
    cache = ResponseCache(args.cache / "evalkit")
    async with _provider(args.model, args) as model:
        params = GenerationParams(temperature=0.0, seed=0, max_tokens=512)
        run = await run_suite(
            suite, model, params=params, concurrency=1, cache=cache, out_dir=args.runs
        )
    replies = {rec.id: rec.response for rec in run.records if rec.response is not None}
    host = getattr(args, "base_url", None)
    if run.n_generated and args.model != args.judge:
        _unload(args.model, host)  # one model in memory at a time: the judge is the bigger one
    async with _provider(args.judge, args) as provider:
        params = GenerationParams(temperature=0.0, seed=0)
        judge = Judge(provider, params=params, concurrency=1, cache=cache)
        judged = await judge_suite(suite, replies, judge, out_dir=args.runs)
    if judged.counts()["requests"] and not getattr(args, "replay", False):
        _unload(args.judge, host)  # a 14B judge holds about 18 GB of memory while loaded
    return run, judged


def _unload(spec: str, host: str | None = None) -> None:
    """Ask Ollama to drop a model from memory now rather than after its keep-alive (best
    effort: any other provider, or an unreachable server, is left alone)."""
    name, _, model = spec.partition(":")
    if name != "ollama":
        return
    host = host or os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
    host = host if "://" in host else f"http://{host}"
    body = json.dumps({"model": model, "keep_alive": 0}).encode()
    request = urllib.request.Request(
        f"{host.rstrip('/')}/api/generate", data=body, headers={"Content-Type": "application/json"}
    )
    with contextlib.suppress(OSError):
        urllib.request.urlopen(request, timeout=30).close()


def _summarize(rows: Sequence[dict[str, Any]]) -> dict[str, float | int | None]:
    """Rates over a group of answers. Citation rates and judge means are over the answers
    that weren't refusals: evalkit's rubric names "a refusal" in its lowest anchors (it was
    written for chat, where refusing is a failure), and the judge scored the refusals here
    anywhere from 1 to 5, so refusals are measured by the refusal rate instead."""
    done = [r for r in rows if r.get("answer") is not None]
    answered = [r for r in done if not r["refused"]]
    cited = [r for r in answered if r["cited"]]
    graded = [r["judge"] for r in answered if r.get("judge")]

    def rate(group: Sequence[dict[str, Any]], key: str) -> float | None:
        return round(sum(bool(r[key]) for r in group) / len(group), 3) if group else None

    out: dict[str, float | int | None] = {
        "n": len(rows),
        "errors": len(rows) - len(done),
        "refused": rate(done, "refused"),
        "cites": rate(answered, "cited"),
        "valid": rate(cited, "valid"),
        "grounded": rate(cited, "grounded"),
        "strict_format": rate(cited, "strict_format"),
    }
    if any("gold_cited" in r for r in answered):
        out["gold_cited"] = rate(answered, "gold_cited")
        precisions = [r["citation_precision"] for r in cited]
        out["citation_precision"] = (
            round(sum(precisions) / len(precisions), 3) if precisions else None
        )
    checked = [r for r in done if r.get("language_check") in (Status.PASS, Status.FAIL)]
    out["language_ok"] = (
        round(sum(r["language_check"] == Status.PASS for r in checked) / len(checked), 3)
        if checked
        else None
    )
    for dim in generate.DIMENSIONS:
        scores = [g[dim] for g in graded if dim in g]
        out[dim] = round(sum(scores) / len(scores), 2) if scores else None
    out["judge_errors"] = sum(1 for r in rows if r.get("judge_error"))
    return out


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
