"""pdp-rag: the text of UU PDP into a pgvector index, and search over it."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from pathlib import Path

import psycopg

from pdp_rag_eval import chunking, embed, law, source, store

DEFAULT_TEXT = Path("data/uu-27-2022.txt")
DEFAULT_CACHE = Path("data/cache")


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

    p = sub.add_parser("search", help="the k nearest chunks to a question")
    p.add_argument("query")
    p.add_argument("--strategy", default="structural")
    p.add_argument("-k", type=int, default=5)
    p.add_argument("--embedder", default=embed.DEFAULT_MODEL, help=emb_help)
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--database-url", help=url_help)
    return parser


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
