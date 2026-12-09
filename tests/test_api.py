from __future__ import annotations

from pathlib import Path

import pytest
from evalkit.prompts import Prompt
from evalkit.providers.base import Completion, GenerationParams, Provider, ProviderError
from fastapi.testclient import TestClient

from pdp_rag_eval import api, cli

from .conftest import TEXT


class Fixed(Provider):
    """Answers with a citation to the first context label, and one that doesn't exist."""

    name = "fixed"

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        if "fail" in prompt.user:
            raise ProviderError("down", retryable=False)
        first = prompt.user.split("[", 1)[1].split("]", 1)[0]
        return Completion(
            text=f"Ya [{first}] [Pasal 99].", model=self.model, finish_reason="stop",
            input_tokens=120, output_tokens=9,
        )  # fmt: skip


@pytest.fixture
def client(empty_db: str, tmp_path: Path) -> TestClient:
    common = ["--embedder", "fake-hash", "--database-url", empty_db, "--cache", str(tmp_path)]
    assert cli.main(["ingest", "--strategies", "structural", "--text", str(TEXT), *common]) == 0
    settings = api.Settings(
        database_url=empty_db, model="fixed:x", embedder="fake-hash", cache=tmp_path, text=TEXT
    )
    return TestClient(api.create_app(settings, lambda spec: Fixed(spec)))


@pytest.mark.postgres
def test_ask_answers_checks_citations_and_traces(client: TestClient) -> None:
    with client:
        r = client.post("/ask", json={"question": "Kapan notifikasi kegagalan pelindungan data?"})
        assert r.status_code == 200
        body = r.json()
        assert body["lang"] == "id"  # detected
        assert len(body["chunks"]) == 5
        first = body["chunks"][0]["citation"].replace("(", "").replace(")", "")
        assert body["citations"] == [
            {"citation": first, "exists": True, "in_context": True},
            {"citation": "Pasal 99", "exists": False, "in_context": False},
        ]
        assert body["refused"] is False
        assert body["tokens"] == {"input": 120, "output": 9}
        assert set(body["latency_ms"]) == {"retrieval", "generation", "total"}
        [trace] = client.get("/traces", params={"limit": 1}).json()
        assert trace["id"] == body["trace_id"]
        assert trace["answer"] == body["answer"]
        assert trace["retrieved"][0]["citation"] == body["chunks"][0]["citation"]
        assert trace["citations"][1] == {
            "citation": "Pasal 99",
            "exists": False,
            "in_context": False,
        }
        assert trace["error"] is None


@pytest.mark.postgres
def test_a_failed_generation_is_a_502_and_still_traced(client: TestClient) -> None:
    with client:
        r = client.post("/ask", json={"question": "this should fail", "lang": "en"})
        assert r.status_code == 502
        assert "down" not in r.json()["detail"]  # the detail stays in the trace
        [trace] = client.get("/traces", params={"limit": 1}).json()
        assert trace["error"] == "ProviderError"  # the kind only: messages can name hosts
        assert trace["answer"] is None
        assert r.json()["detail"] == f"the generator failed (ProviderError; trace {trace['id']})"


@pytest.mark.postgres
def test_input_validation_and_health(client: TestClient) -> None:
    with client:
        assert client.post("/ask", json={"question": "a"}).status_code == 422
        assert client.post("/ask", json={"question": "abc", "lang": "fr"}).status_code == 422
        assert client.get("/traces", params={"limit": 0}).status_code == 422
        health = client.get("/health").json()
        assert health["status"] == "ok"
        assert health["chunks"]["structural"] == 156


@pytest.mark.postgres
def test_health_is_503_without_an_index(empty_db: str, tmp_path: Path) -> None:
    settings = api.Settings(database_url=empty_db, embedder="fake-hash", cache=tmp_path, text=TEXT)
    with TestClient(api.create_app(settings, lambda spec: Fixed(spec))) as client:
        r = client.get("/health")
        assert r.status_code == 503
        assert "run pdp-rag ingest" in r.json()["detail"]


@pytest.mark.postgres
def test_a_retrieval_failure_is_a_503_and_traced(empty_db: str, tmp_path: Path) -> None:
    settings = api.Settings(database_url=empty_db, embedder="fake-hash", cache=tmp_path, text=TEXT)
    with TestClient(api.create_app(settings, lambda spec: Fixed(spec))) as client:
        r = client.post("/ask", json={"question": "anything at all"})  # no index: no chunks
        assert r.status_code == 503
        [trace] = client.get("/traces", params={"limit": 1}).json()
        assert r.json()["detail"] == f"retrieval failed (LookupError; trace {trace['id']})"
        assert trace["error"] == "LookupError"
        assert trace["retrieved"] == []
