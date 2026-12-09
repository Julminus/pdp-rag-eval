from __future__ import annotations

import pytest

from pdp_rag_eval import chunking, law


def test_structural_is_one_chunk_per_clause(pasals: list[law.Pasal]) -> None:
    chunks = chunking.chunk(pasals, "structural")
    assert len(chunks) == sum(len(p.ayat) for p in pasals) == 156
    assert [c.index for c in chunks] == list(range(156))
    c = next(c for c in chunks if c.citation == "Pasal 20 ayat (2)")
    assert c.pasals == (20,)
    assert c.ayat == 2
    assert c.text.startswith("UU PDP Pasal 20 ayat (2) (BAB VI Kewajiban Pengendali")
    assert len({c.citation for c in chunks}) == 156


@pytest.mark.parametrize("size", [256, 512])
def test_fixed_windows_cover_every_word(pasals: list[law.Pasal], size: int) -> None:
    chunks = chunking.chunk(pasals, f"fixed-{size}")
    words = [
        w
        for p in pasals
        for w in (
            "\n".join(
                [f"Pasal {p.number}"]
                + [(f"({a.number}) " if a.number else "") + a.text for a in p.ayat]
            )
        ).split()
    ]
    step = size - chunking.OVERLAP
    assert all(c.words <= size for c in chunks)
    assert chunks[0].text.split() == words[:size]
    assert chunks[1].text.split()[: chunking.OVERLAP] == words[step : step + chunking.OVERLAP]
    rebuilt = chunks[0].text.split() + [
        w for c in chunks[1:] for w in c.text.split()[chunking.OVERLAP :]
    ]
    assert rebuilt == words  # nothing lost, nothing repeated beyond the overlap
    assert chunks[0].pasals[0] == 1
    assert chunks[-1].pasals[-1] == 76
    assert all(list(c.pasals) == sorted(set(c.pasals)) for c in chunks)
    for c in chunks:
        first, last = c.pasals[0], c.pasals[-1]
        assert c.citation == (f"Pasal {first}" if first == last else f"Pasal {first}-{last}")


def test_bad_arguments(pasals: list[law.Pasal]) -> None:
    with pytest.raises(ValueError, match="overlap must be"):
        chunking.fixed(pasals, 32, overlap=32)
    with pytest.raises(ValueError, match="unknown strategy 'fixed-big'"):
        chunking.chunk(pasals, "fixed-big")
