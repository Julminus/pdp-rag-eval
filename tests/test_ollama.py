"""Real bge-m3 through Ollama: opt-in (PDP_OLLAMA=1), never in CI."""

from __future__ import annotations

import os

import pytest

from pdp_rag_eval import chunking, embed, law, store

pytestmark = [
    pytest.mark.ollama,
    pytest.mark.postgres,
    pytest.mark.skipif(
        os.environ.get("PDP_OLLAMA") != "1", reason="set PDP_OLLAMA=1 to use Ollama"
    ),
]


@pytest.mark.parametrize(
    ("question", "pasal"),
    [
        ("Berapa lama batas waktu pemberitahuan kegagalan pelindungan data pribadi?", 46),
        ("How long does a controller have to report a personal data breach?", 46),
        ("Data pribadi apa saja yang termasuk data yang bersifat spesifik?", 4),
    ],
)
def test_bge_m3_finds_the_article(
    empty_db: str, pasals: list[law.Pasal], question: str, pasal: int
) -> None:
    e = embed.OllamaEmbedder()
    chunks = chunking.chunk(pasals, "structural")
    store.init(empty_db)
    store.write(chunks, e.embed([c.text for c in chunks]), e.name, empty_db)
    hits = store.search(e.embed([question])[0], "structural", e.name, 3, empty_db)
    assert pasal in {n for h in hits for n in h.pasals}
