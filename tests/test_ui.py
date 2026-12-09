from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest

pytest.importorskip("streamlit", reason="the ui extra: uv sync --extra ui")

from streamlit.testing.v1 import AppTest

from pdp_rag_eval import ui

PAGE = Path(ui.__file__)
ANSWER: dict[str, Any] = {
    "trace_id": 7,
    "lang": "en",
    "answer": "Within 3 x 24 hours [Pasal 46 ayat 1].",
    "refused": False,
    "citations": [
        {"citation": "Pasal 46 ayat 1", "exists": True, "in_context": True},
        {"citation": "Pasal 99", "exists": False, "in_context": False},
        {"citation": "Pasal 5", "exists": True, "in_context": False},
    ],
    "chunks": [{"citation": "Pasal 46 ayat (1)", "text": "Dalam hal ...", "score": 0.71}],
    "latency_ms": {"retrieval": 12.0, "generation": 900.0, "total": 912.0},
    "tokens": {"input": 800, "output": 20},
}


def test_badges_say_what_is_wrong_with_a_citation() -> None:
    marks = [ui.badge(c) for c in ANSWER["citations"]]
    assert marks == [
        "✅ Pasal 46 ayat 1",
        "❌ Pasal 99 (not in the law)",
        "⚠️ Pasal 5 (not among the retrieved clauses)",
    ]


def test_the_page_shows_the_answer_citations_and_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[dict[str, Any]] = []

    def post(url: str, json: dict[str, Any], timeout: float) -> httpx.Response:
        sent.append(json)
        return httpx.Response(200, json=ANSWER)

    monkeypatch.setattr(httpx, "post", post)
    at = AppTest.from_file(str(PAGE)).run()
    at.chat_input[0].set_value("How fast must a breach be reported?").run()
    assert not at.exception
    assert sent == [{"question": "How fast must a breach be reported?"}]  # "auto": no lang
    shown = [m.value for m in at.markdown]
    assert "Within 3 x 24 hours [Pasal 46 ayat 1]." in shown
    assert "❌ Pasal 99 (not in the law)" in shown
    assert "**Pasal 46 ayat (1)** (similarity 0.71)" in shown


def test_the_page_reports_an_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def post(url: str, json: dict[str, Any], timeout: float) -> httpx.Response:
        return httpx.Response(502, json={"detail": "the generator failed (trace 3)"})

    monkeypatch.setattr(httpx, "post", post)
    at = AppTest.from_file(str(PAGE)).run()
    at.chat_input[0].set_value("anything").run()
    assert at.error[0].value == "The API answered 502: the generator failed (trace 3)"


def test_a_question_in_the_link_is_asked_on_load(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[dict[str, Any]] = []

    def post(url: str, json: dict[str, Any], timeout: float) -> httpx.Response:
        sent.append(json)
        return httpx.Response(200, json=ANSWER)

    monkeypatch.setattr(httpx, "post", post)
    at = AppTest.from_file(str(PAGE))
    at.query_params["q"] = "Berapa lama?"
    at.run()
    assert sent == [{"question": "Berapa lama?"}]
    at.radio[0].set_value("id").run()  # another interaction: the link's question isn't re-asked
    assert len(sent) == 1


def test_a_plain_text_error_page_is_shown_not_crashed_on(monkeypatch: pytest.MonkeyPatch) -> None:
    def post(url: str, json: dict[str, Any], timeout: float) -> httpx.Response:
        return httpx.Response(500, text="Internal Server Error")

    monkeypatch.setattr(httpx, "post", post)
    at = AppTest.from_file(str(PAGE)).run()
    at.chat_input[0].set_value("anything").run()
    assert not at.exception
    assert at.error[0].value == "The API answered 500: Internal Server Error"
