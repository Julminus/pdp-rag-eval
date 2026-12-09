"""pdp-rag: the text of UU PDP into a pgvector index, and search over it."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from pathlib import Path

import psycopg

from pdp_rag_eval import chunking, embed, evaluate, law, retrieval, source, store

DEFAULT_TEXT = Path("data/uu-27-2022.txt")
DEFAULT_CACHE = Path("data/cache")
DEFAULT_GOLDEN = Path("data/golden/questions.yaml")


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
        elif args.command == "search":
            embedder = embed.make(args.embedder, args.cache)
            [vector] = embedder.embed([args.query])
            hits = store.search(vector, args.strategy, embedder.name, args.k, args.database_url)
            for hit in hits:
                lines = hit.text.splitlines()
                body = (lines[1:2] or lines or [""])[0]  # the clause, not the header line
                print(f"{hit.score:.3f}  {hit.citation:<22} {body[:90]}")
    except (OSError, ValueError, psycopg.Error) as exc:
        hint = " (is Postgres up? `make db`)" if isinstance(exc, psycopg.OperationalError) else ""
        print(f"error: {exc}{hint}", file=sys.stderr)
        return 1
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pdp-rag", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    url_help = "Postgres URL (default: $PDP_DATABASE_URL, else the compose.yaml pgvector)"
    emb_help = f"bge-m3 via Ollama (default), another Ollama model, or {embed.FakeEmbedder.name}"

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
    p.add_argument("--database-url", help=url_help)

    p = sub.add_parser("search", help="the k nearest chunks to a question")
    p.add_argument("query")
    p.add_argument("--strategy", default="structural")
    p.add_argument("-k", type=int, default=5)
    p.add_argument("--embedder", default=embed.DEFAULT_MODEL, help=emb_help)
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--database-url", help=url_help)
    return parser


def run_evaluation(args: argparse.Namespace) -> dict[str, object]:
    """Scores for every strategy x retriever: overall, by language, by question type, and
    per question (its top-5 citations), so a regression can be traced to its questions."""
    pasals = law.load(args.text)
    questions = evaluate.load_questions(args.golden, pasals)
    embedder = embed.make(args.embedder, args.cache)
    results: dict[str, object] = {}
    by_strategy = {strategy: chunking.chunk(pasals, strategy) for strategy in args.strategies}
    for strategy, chunks in by_strategy.items():
        r = retrieval.Retriever(strategy, chunks, embedder, args.database_url)
        for name in args.retrievers:
            rows, per_question = [], {}
            for q in questions:
                hits = r.search(q.question, name, 10)
                row = evaluate.score(q, hits, clauses=strategy == "structural", pool=chunks)
                rows.append((q, row))
                per_question[q.id] = {"top5": [h.citation for h in hits[:5]], **row}
            groups: dict[str, list[dict[str, float]]] = {}
            for q, row in rows:
                for g in (f"lang={q.lang}", f"type={q.type}", f"difficulty={q.difficulty}"):
                    groups.setdefault(g, []).append(row)
            results[f"{strategy}/{name}"] = {
                "overall": evaluate.summarize([row for _, row in rows]),
                **{g: evaluate.summarize(v) for g, v in sorted(groups.items())},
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
        "results": results,
    }


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
