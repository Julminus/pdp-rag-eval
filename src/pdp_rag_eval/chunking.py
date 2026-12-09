"""Two ways to cut the law into chunks for retrieval.

- structural: one chunk per clause (ayat), or per article when it has none, with the
  article's chapter as a first line. Every chunk is exactly one citable unit, so the
  answer can cite what it retrieved ("Pasal 20 ayat (2)").
- fixed-N: windows of N words over the articles' text, overlapping by OVERLAP words,
  blind to the structure: the baseline. A window lists every article it touches, so a
  retrieval can still be scored against gold articles.

Sizes are in words, not model tokens: bge-m3's tokenizer splits Indonesian words into
about 1.5 tokens on average, so a 512-word window is about 750 tokens, within its 8,192.
"""

from __future__ import annotations

from dataclasses import dataclass

from pdp_rag_eval.law import Pasal

OVERLAP = 32
STRATEGIES = ("structural", "fixed-256", "fixed-512")


@dataclass(frozen=True)
class Chunk:
    strategy: str
    index: int  # order within the strategy
    text: str  # what is embedded and shown to the model
    pasals: tuple[int, ...]  # every article the chunk contains (one for structural)
    ayat: int | None  # structural only: the clause, if numbered
    citation: str  # "Pasal 20 ayat (2)", or "Pasal 5-7" for a window

    @property
    def words(self) -> int:
        return len(self.text.split())


def structural(pasals: list[Pasal]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for p in pasals:
        for a in p.ayat:
            cite = p.citation(a.number)
            header = f"UU PDP {cite} (BAB {p.bab} {p.bab_title.title()})"
            chunks.append(
                Chunk("structural", len(chunks), f"{header}\n{a.text}", (p.number,), a.number, cite)
            )
    return chunks


def fixed(pasals: list[Pasal], size: int, overlap: int = OVERLAP) -> list[Chunk]:
    """Word windows over 'Pasal N' + its clauses, article after article."""
    if not 0 <= overlap < size:
        raise ValueError(f"overlap must be at least 0 and below size ({size}), not {overlap}")
    words: list[tuple[str, int]] = []  # each word and the article it is in
    for p in pasals:
        body = [f"Pasal {p.number}"]
        body += [(f"({a.number}) " if a.number is not None else "") + a.text for a in p.ayat]
        words += [(w, p.number) for w in "\n".join(body).split()]
    chunks: list[Chunk] = []
    step = size - overlap
    for start in range(0, max(len(words) - overlap, 1), step):
        window = words[start : start + size]
        touched = tuple(sorted({n for _, n in window}))
        cite = f"Pasal {touched[0]}" + (f"-{touched[-1]}" if len(touched) > 1 else "")
        text = " ".join(w for w, _ in window)
        chunks.append(Chunk(f"fixed-{size}", len(chunks), text, touched, None, cite))
    return chunks


def chunk(pasals: list[Pasal], strategy: str) -> list[Chunk]:
    if strategy == "structural":
        return structural(pasals)
    if strategy.startswith("fixed-") and strategy[6:].isdigit():
        return fixed(pasals, int(strategy[6:]))
    raise ValueError(f"unknown strategy {strategy!r}; known: {', '.join(STRATEGIES)}")
