from __future__ import annotations

import pytest

from pdp_rag_eval import chunking, embed, law, store

pytestmark = pytest.mark.postgres


def test_write_search_and_replace(empty_db: str, pasals: list[law.Pasal]) -> None:
    store.init(empty_db)
    store.init(empty_db)  # idempotent
    e = embed.FakeEmbedder()
    chunks = chunking.chunk(pasals, "structural")
    assert store.write(chunks, e.embed([c.text for c in chunks]), e.name, empty_db) == 156
    target = next(c for c in chunks if c.citation == "Pasal 46 ayat (1)")
    [top, *_] = store.search(e.embed([target.text])[0], "structural", 3, empty_db)
    assert (top.citation, top.pasals, top.ayat) == ("Pasal 46 ayat (1)", (46,), 1)
    assert top.score == pytest.approx(1.0, abs=1e-5)
    fixed = chunking.chunk(pasals, "fixed-512")
    store.write(fixed, e.embed([c.text for c in fixed]), e.name, empty_db)
    store.write(chunks[:10], e.embed([c.text for c in chunks[:10]]), e.name, empty_db)  # replaces
    assert store.counts(empty_db) == {"structural": 10, "fixed-512": len(fixed)}


def test_bad_writes(empty_db: str, pasals: list[law.Pasal]) -> None:
    store.init(empty_db)
    chunks = chunking.chunk(pasals, "structural")[:2] + chunking.chunk(pasals, "fixed-256")[:1]
    with pytest.raises(ValueError, match="2 chunks but 1 vectors"):
        store.write(chunks[:2], [[0.0] * 1024], "x", empty_db)
    with pytest.raises(ValueError, match="one strategy at a time"):
        store.write(chunks, [[0.0] * 1024] * 3, "x", empty_db)
