"""A chat page over the API: the answer, each citation marked as found in the law and in the
retrieved context or not, the retrieved clauses, and the request's timings.

    uv sync --extra ui
    uv run streamlit run src/pdp_rag_eval/ui.py     # the API at PDP_API_URL (default :8000)
"""

from __future__ import annotations

import os
from typing import Any

import httpx
import streamlit as st

API = os.environ.get("PDP_API_URL", "http://127.0.0.1:8000")


def badge(citation: dict[str, Any]) -> str:
    """One citation, marked: found in the law and retrieved, or what's wrong with it."""
    if not citation["exists"]:
        return f"❌ {citation['citation']} (not in the law)"
    if not citation["in_context"]:
        return f"⚠️ {citation['citation']} (not among the retrieved clauses)"
    return f"✅ {citation['citation']}"


def main() -> None:
    st.set_page_config(page_title="UU PDP Q&A", page_icon="⚖️")
    st.title("UU PDP: ask the law")
    st.caption(
        "Answers from Indonesia's Personal Data Protection Law (UU No. 27/2022), citing its "
        "articles. Not legal advice: check every citation against the law."
    )
    lang = st.radio("Answer in", ["auto", "id", "en"], horizontal=True)
    # ?q=... asks once on load (popped, so a later rerun doesn't ask it again)
    question = st.chat_input("Ask in Indonesian or English") or st.query_params.pop("q", None)
    if not question:
        return
    st.chat_message("user").write(question)
    payload: dict[str, Any] = {"question": question}
    if lang != "auto":
        payload["lang"] = lang
    try:
        r = httpx.post(f"{API}/ask", json=payload, timeout=180)
    except httpx.HTTPError as exc:
        st.error(f"The API at {API} didn't answer ({type(exc).__name__}).")
        return
    if r.status_code != 200:
        try:
            detail = r.json().get("detail", "")
        except ValueError:  # a plain-text error page
            detail = r.text[:200]
        st.error(f"The API answered {r.status_code}: {detail}")
        return
    body = r.json()
    with st.chat_message("assistant"):
        st.write(body["answer"])
        if body["refused"]:
            st.info("The retrieved clauses didn't answer this, so the model declined.")
        for citation in body["citations"]:
            st.markdown(badge(citation))
        ms = body["latency_ms"]
        st.caption(
            f"retrieval {ms['retrieval']:.0f} ms · generation {ms['generation']:.0f} ms · "
            f"trace {body['trace_id']}"
        )
    with st.expander(f"The {len(body['chunks'])} retrieved clauses"):
        for chunk in body["chunks"]:
            st.markdown(f"**{chunk['citation']}** (similarity {chunk['score']:.2f})")
            st.text(chunk["text"])


if __name__ == "__main__":  # streamlit runs this file as __main__
    main()
