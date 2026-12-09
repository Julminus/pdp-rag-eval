"""The vector store: Postgres with pgvector (the compose.yaml service).

One table holds every strategy's chunks; a search names its strategy. Writing a strategy
replaces its rows in one transaction, so re-ingesting is safe and a failed run leaves the
previous index in place. Similarity is cosine, with an HNSW index.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from pdp_rag_eval.chunking import Chunk
from pdp_rag_eval.embed import DIM

DEFAULT_URL = "postgresql://pdp:pdp@127.0.0.1:5434/pdp"

SCHEMA = f"""
create extension if not exists vector;
create table if not exists chunks (
    strategy text not null,
    chunk_index int not null,
    citation text not null,
    pasals int[] not null,
    ayat int,
    text text not null,
    embedder text not null,
    embedding vector({DIM}) not null,
    primary key (strategy, chunk_index)
);
create index if not exists chunks_embedding_hnsw on chunks using hnsw (embedding vector_cosine_ops);
create table if not exists traces (
    id bigserial primary key,
    at timestamptz not null default now(),
    question text not null,
    lang text not null,
    strategy text not null,
    retriever text not null,
    model text not null,
    retrieved jsonb not null,  -- [{"citation", "score"}], in rank order
    answer text,
    refused boolean,
    citations jsonb,  -- [{"citation", "exists", "in_context"}]
    retrieval_ms real,
    generation_ms real,
    total_ms real,
    input_tokens int,
    output_tokens int,
    error text
);
"""

TRACE_FIELDS = (
    "question", "lang", "strategy", "retriever", "model", "retrieved", "answer", "refused",
    "citations", "retrieval_ms", "generation_ms", "total_ms", "input_tokens", "output_tokens",
    "error",
)  # fmt: skip


def database_url() -> str:
    return os.environ.get("PDP_DATABASE_URL") or DEFAULT_URL


def _vector(v: Sequence[float]) -> str:
    return "[" + ",".join(f"{x:.9g}" for x in v) + "]"  # float4 round-trips at 9 digits


@dataclass(frozen=True)
class Hit:
    citation: str
    pasals: tuple[int, ...]
    ayat: int | None
    text: str
    score: float  # cosine similarity, 1 is identical


def init(url: str | None = None) -> None:
    with psycopg.connect(url or database_url()) as conn:
        conn.execute(SCHEMA)


def write(
    chunks: Sequence[Chunk],
    vectors: Sequence[Sequence[float]],
    embedder: str,
    url: str | None = None,
) -> int:
    """Replace the strategy's rows with these chunks; returns how many were written."""
    if len(chunks) != len(vectors):
        raise ValueError(f"{len(chunks)} chunks but {len(vectors)} vectors")
    strategies = {c.strategy for c in chunks}
    if len(strategies) != 1:
        raise ValueError(f"write one strategy at a time, not {sorted(strategies)}")
    with psycopg.connect(url or database_url()) as conn, conn.cursor() as cur:
        cur.execute("delete from chunks where strategy = %s", (chunks[0].strategy,))
        with cur.copy(
            "copy chunks (strategy, chunk_index, citation, pasals, ayat, text, embedder, embedding) from stdin"  # noqa: E501
        ) as copy:
            for c, v in zip(chunks, vectors, strict=True):
                copy.write_row(
                    (
                        c.strategy,
                        c.index,
                        c.citation,
                        list(c.pasals),
                        c.ayat,
                        c.text,
                        embedder,
                        _vector(v),
                    )
                )
    return len(chunks)


def search(
    vector: Sequence[float], strategy: str, embedder: str, k: int = 5, url: str | None = None
) -> list[Hit]:
    """The k chunks nearest to the vector, among the strategy's chunks embedded by the same
    model (vectors from two models aren't comparable).

    shortcut: at this size Postgres scans and sorts exactly instead of using the HNSW index.
    On a table big enough for the planner to pick HNSW, the strategy filter would apply after
    the index scan (capped by hnsw.ef_search, 40) and could return fewer than k rows; then
    `set hnsw.iterative_scan = relaxed_order` or one index per strategy.
    """
    with psycopg.connect(url or database_url()) as conn:
        indexed = {
            r[0]
            for r in conn.execute(
                "select distinct embedder from chunks where strategy = %s", (strategy,)
            )
        }
        if indexed and embedder not in indexed:
            raise ValueError(
                f"{strategy!r} was indexed with {', '.join(sorted(indexed))}, not {embedder}; "
                "search with that embedder or re-ingest"
            )
        rows = conn.execute(
            "select citation, pasals, ayat, text, 1 - (embedding <=> %s::vector) as score "
            "from chunks where strategy = %s and embedder = %s "
            "order by embedding <=> %s::vector limit %s",
            (_vector(vector), strategy, embedder, _vector(vector), k),
        ).fetchall()
    return [Hit(r[0], tuple(r[1]), r[2], r[3], float(r[4])) for r in rows]


def trace(row: dict[str, Any], url: str | None = None) -> int:
    """Log one request; returns its id. JSON fields are stored as jsonb."""
    values = [
        Jsonb(row[f]) if f in ("retrieved", "citations") else row.get(f) for f in TRACE_FIELDS
    ]
    columns = ", ".join(TRACE_FIELDS)
    marks = ", ".join(["%s"] * len(TRACE_FIELDS))
    with psycopg.connect(url or database_url()) as conn:
        found = conn.execute(
            f"insert into traces ({columns}) values ({marks}) returning id",
            values,
        ).fetchone()
    assert found is not None
    return int(found[0])


def traces(limit: int = 20, url: str | None = None) -> list[dict[str, Any]]:
    """The latest requests, newest first."""
    with psycopg.connect(url or database_url(), row_factory=dict_row) as conn:
        rows = conn.execute("select * from traces order by id desc limit %s", (limit,)).fetchall()
    return [{**r, "at": r["at"].isoformat()} for r in rows]


def counts(url: str | None = None) -> dict[str, int]:
    with psycopg.connect(url or database_url()) as conn:
        rows = conn.execute("select strategy, count(*) from chunks group by strategy").fetchall()
    return {s: int(n) for s, n in rows}
