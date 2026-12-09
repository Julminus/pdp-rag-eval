"""The HTTP API: `POST /ask` answers a question about UU PDP with cited articles, and every
request is traced to Postgres (`GET /traces`).

The defaults are the setup the experiment matrix measured as best value: clause chunks,
dense retrieval, the top 5, qwen2.5:7b through Ollama (via llm-evalkit's provider), the same
prompts as the evaluation. Each answer goes through the evaluation's citation checks, so a
client can show which citations exist in the law and which were in the retrieved context.

Configured by environment variables: PDP_DATABASE_URL, PDP_MODEL (an llm-evalkit spec),
PDP_EMBEDDER, OLLAMA_URL (embeddings) and OLLAMA_HOST (the generator).
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, NoReturn

import psycopg
from evalkit.langdetect import detect_language
from evalkit.prompts import build_prompt
from evalkit.providers import make_provider
from evalkit.providers.base import (
    GenerationParams,
    Provider,
    ProviderConfigError,
    ProviderError,
)
from evalkit.schema import EvalCase
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from pdp_rag_eval import chunking, embed, generate, law, retrieval, store

PARAMS = GenerationParams(temperature=0.0, seed=0, max_tokens=512)
log = logging.getLogger("pdp_rag_eval.api")


class NothingIndexed(Exception):
    """Retrieval returned nothing: the index for the strategy is empty."""


@dataclass
class Settings:
    database_url: str = field(default_factory=store.database_url)
    model: str = field(default_factory=lambda: os.environ.get("PDP_MODEL", "ollama:qwen2.5:7b"))
    embedder: str = field(default_factory=lambda: os.environ.get("PDP_EMBEDDER", "bge-m3"))
    text: Path = Path("data/uu-27-2022.txt")
    strategy: str = "structural"
    retriever: str = "dense"
    k: int = 5


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    lang: Literal["id", "en"] | None = None  # None: detected from the question


class Chunk(BaseModel):
    citation: str
    text: str
    score: float


class Citation(BaseModel):
    citation: str
    exists: bool  # the article (and clause) is in the law
    in_context: bool  # it was among the retrieved chunks


class Answer(BaseModel):
    trace_id: int
    lang: Literal["id", "en"]
    answer: str
    refused: bool
    citations: list[Citation]
    chunks: list[Chunk]
    latency_ms: dict[str, float]
    tokens: dict[str, int | None]


def create_app(
    settings: Settings | None = None,
    provider_factory: Callable[[str], Provider] = make_provider,
) -> FastAPI:
    settings = settings or Settings()
    pasals = law.load(settings.text)
    index = generate.clause_index(pasals)
    retriever = retrieval.Retriever(
        settings.strategy,
        chunking.chunk(pasals, settings.strategy),
        embed.make(settings.embedder),  # no disk cache: every user question would grow it
        settings.database_url,
    )

    async def fail(trace: dict[str, Any], status: int, what: str, exc: Exception) -> NoReturn:
        """Trace a failed request (the error's kind only: the full message, which can name
        hosts, goes to the server log), then answer with the kind and the trace id."""
        log.error("%s: %s", what, exc)
        trace["error"] = type(exc).__name__
        trace["total_ms"] = round(1000 * (time.perf_counter() - trace.pop("_started")), 1)
        try:
            trace_id = await asyncio.to_thread(store.trace, trace, settings.database_url)
        except psycopg.Error:
            log.exception("the trace of a failed request couldn't be written")
            raise HTTPException(status, f"{what} ({type(exc).__name__})") from exc
        raise HTTPException(status, f"{what} ({type(exc).__name__}; trace {trace_id})") from exc

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await asyncio.to_thread(store.init, settings.database_url)  # the traces table
        yield

    app = FastAPI(title="pdp-rag-eval", lifespan=lifespan)

    @app.post("/ask")
    async def ask(body: Ask) -> Answer:
        started = time.perf_counter()
        lang = body.lang or detect_language(body.question).language or "id"
        trace: dict[str, Any] = {
            "question": body.question,
            "lang": lang,
            "strategy": settings.strategy,
            "retriever": settings.retriever,
            "model": settings.model,
            "retrieved": [],
            "citations": [],
            "_started": started,
        }
        try:
            hits = await asyncio.to_thread(
                retriever.search, body.question, settings.retriever, settings.k
            )
        except (OSError, ValueError, psycopg.Error) as exc:
            await fail(trace, 503, "retrieval failed", exc)
        if not hits:
            await fail(trace, 503, "retrieval failed", NothingIndexed("no chunks indexed"))
        retrieved_at = time.perf_counter()
        trace["retrieved"] = [{"citation": h.citation, "score": round(h.score, 4)} for h in hits]
        trace["retrieval_ms"] = round(1000 * (retrieved_at - started), 1)
        case = EvalCase.model_validate(generate.case("api", lang, body.question, hits, []))
        try:
            async with provider_factory(settings.model) as provider:
                done = await provider.generate(build_prompt(case), PARAMS)
        except (ProviderError, ProviderConfigError) as exc:
            await fail(trace, 502, "the generator failed", exc)
        finished = time.perf_counter()
        del trace["_started"]
        cited, _ = generate.citations(done.text)
        citations = [
            Citation(
                citation=generate.cite(p, a),
                exists=generate.exists(p, a, index),
                in_context=generate.in_context(p, a, hits),
            )
            for p, a in cited
        ]
        latency = {
            "retrieval": trace["retrieval_ms"],
            "generation": round(1000 * (finished - retrieved_at), 1),
            "total": round(1000 * (finished - started), 1),
        }
        trace |= {
            "answer": done.text,
            "refused": generate.refused(done.text),
            "citations": [c.model_dump() for c in citations],
            "generation_ms": latency["generation"],
            "total_ms": latency["total"],
            "input_tokens": done.input_tokens,
            "output_tokens": done.output_tokens,
        }
        trace_id = await asyncio.to_thread(store.trace, trace, settings.database_url)
        return Answer(
            trace_id=trace_id,
            lang=lang,
            answer=done.text,
            refused=trace["refused"],
            citations=citations,
            chunks=[Chunk(citation=h.citation, text=h.text, score=h.score) for h in hits],
            latency_ms=latency,
            tokens={"input": done.input_tokens, "output": done.output_tokens},
        )

    @app.get("/traces")
    async def traces(limit: int = Query(20, ge=1, le=200)) -> list[dict[str, Any]]:
        return await asyncio.to_thread(store.traces, limit, settings.database_url)

    @app.get("/health")
    async def health() -> dict[str, Any]:
        try:
            counts = await asyncio.to_thread(store.counts, settings.database_url)
        except psycopg.Error as exc:
            raise HTTPException(503, f"database: {type(exc).__name__}") from exc
        if not counts.get(settings.strategy):
            raise HTTPException(503, f"no {settings.strategy} chunks indexed: run pdp-rag ingest")
        return {"status": "ok", "chunks": counts}

    return app
