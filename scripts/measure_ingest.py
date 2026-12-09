"""Time the ingest of every chunking strategy with bge-m3, from an empty embedding cache.

Ollama must be running with bge-m3. The model is loaded with one call before the clock
starts, so the times are embedding and writing, not loading. Uses its own database,
pdp_measure, on the server PDP_DATABASE_URL points at (default: the compose.yaml one).

    uv run python scripts/measure_ingest.py --out docs/results/ingest-s19.json
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg

from pdp_rag_eval import chunking, embed, law, store

TEXT = Path("data/uu-27-2022.txt")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    server = urlsplit(store.database_url())
    url = urlunsplit(server._replace(path="/pdp_measure"))
    with psycopg.connect(store.database_url(), autocommit=True) as conn:
        if not conn.execute("select 1 from pg_database where datname = 'pdp_measure'").fetchone():
            conn.execute("create database pdp_measure")
        pg = conn.execute("show server_version").fetchone()[0]  # type: ignore[index]
    with psycopg.connect(url) as conn:
        conn.execute("drop table if exists chunks")
    store.init(url)

    pasals = law.load(TEXT)
    model = embed.OllamaEmbedder()
    model.embed(["pemanasan"])  # load the model before timing
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        embedder = embed.CachedEmbedder(model, Path(tmp) / "cache.jsonl")
        for strategy in chunking.STRATEGIES:
            chunks = chunking.chunk(pasals, strategy)
            t = time.perf_counter()
            vectors = embedder.embed([c.text for c in chunks])
            embed_s = time.perf_counter() - t
            t = time.perf_counter()
            store.write(chunks, vectors, embedder.name, url)
            write_s = time.perf_counter() - t
            words = [c.words for c in chunks]
            results[strategy] = {
                "chunks": len(chunks),
                "words_min": min(words),
                "words_median": statistics.median(words),
                "words_max": max(words),
                "words_total": sum(words),
                "embed_s": round(embed_s, 2),
                "chunks_per_s": round(len(chunks) / embed_s, 1),
                "write_s": round(write_s, 3),
            }
    with psycopg.connect(url) as conn:
        size = conn.execute("select pg_total_relation_size('chunks')").fetchone()[0]  # type: ignore[index]
    out = {
        "what": "UU PDP (data/uu-27-2022.txt, with the corrections) chunked three ways, "
        "embedded with bge-m3 through Ollama from an empty cache, written to pgvector",
        "articles": len(pasals),
        "clauses": sum(len(p.ayat) for p in pasals),
        "strategies": results,
        "table_and_index_mb": round(size / 1e6, 2),
        "machine": {"platform": platform.platform(), "postgres": pg, "embedder": model.name},
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(results))


if __name__ == "__main__":
    main()
