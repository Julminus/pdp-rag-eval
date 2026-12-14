"""Answers that cite the law, and the checks on them that need no judge.

The generator gets the top-k chunks, each under its citation label (`[Pasal 20 ayat 2]`),
and a system prompt in the question's language: answer only from the context, cite every
statement with those labels, and reply with one fixed line when the context doesn't answer
the question. Generating and judging run through llm-evalkit (its suite format, runner,
response cache and judge); the citation checks here are deterministic and run on every
answer.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from pdp_rag_eval.chunking import Chunk
from pdp_rag_eval.law import Pasal
from pdp_rag_eval.store import Hit

REFUSAL = {"id": "Tidak ditemukan dalam UU PDP.", "en": "Not found in the PDP Law."}

_RULES = {
    "id": (
        "Anda menjawab pertanyaan tentang Undang-Undang Nomor 27 Tahun 2022 tentang "
        "Pelindungan Data Pribadi (UU PDP), hanya berdasarkan kutipan di dalam <context>. "
        "Jawab dalam bahasa Indonesia, singkat dan langsung. Beri setiap pernyataan sitasi "
        "berupa label kutipan yang mendukungnya, persis dalam bentuk [Pasal 20 ayat 2] atau "
        "[Pasal 5]. Jangan menyebut pasal yang tidak ada di dalam <context>."
    ),
    "en": (
        "You answer questions about Indonesia's Law No. 27 of 2022 on Personal Data "
        "Protection (the PDP Law), using only the excerpts inside <context>, which are in "
        "Indonesian. Answer in English, briefly and directly. Cite every statement with the "
        "label of the excerpt that supports it, exactly in the form [Pasal 20 ayat 2] or "
        "[Pasal 5]. Don't cite articles that aren't in <context>."
    ),
}
_REFUSE = {
    "id": f"Jika <context> tidak menjawab pertanyaan, balas hanya dengan: {REFUSAL['id']}",
    "en": f"If <context> doesn't answer the question, reply only with: {REFUSAL['en']}",
}
# `generate --compare` (opt-in): pick the excerpt that answers the question before citing
# it, for a real clause cited for the wrong point; the reply keeps the same form
COMPARE = {
    "id": (
        "Sebelum memberi sitasi, bandingkan kutipan-kutipan di dalam <context> dan pilih "
        "kutipan yang benar-benar menjawab pertanyaan, bukan yang hanya membahas hal yang "
        "mirip. Jangan tuliskan perbandingannya; tulis hanya jawabannya."
    ),
    "en": (
        "Before citing, compare the excerpts in <context> and pick the one that actually "
        "answers the question, not one that only covers a related point. Don't write out "
        "the comparison; reply only with the answer."
    ),
}
# `generate --sentences` (opt-in): for answers that are only a citation
SENTENCES = {
    "id": "Tulis jawaban dalam kalimat lengkap yang menyebutkan isi ketentuannya; sitasi saja "
    "bukan jawaban.",
    "en": "Write the answer in full sentences that say what the law provides; a citation on "
    "its own is not an answer.",
}
# `generate --cited-sentences` (opt-in, S24f): full sentences that keep their bracketed
# citations (--sentences alone turned 9 more answers into prose citations)
CITED_SENTENCES = {
    "id": "Tulis jawaban dalam kalimat lengkap yang menyebutkan isi ketentuannya, dan akhiri "
    "setiap kalimat dengan label kutipan yang mendukungnya di dalam kurung siku, seperti "
    "[Pasal 20 ayat 2]; sitasi saja bukan jawaban, dan pasal yang disebut tanpa kurung siku "
    "bukan sitasi.",
    "en": "Write the answer in full sentences that say what the law provides, and end each "
    "sentence with the label of the excerpt that supports it in square brackets, like "
    "[Pasal 20 ayat 2]; a citation on its own is not an answer, and an article named "
    "without square brackets is not a citation.",
}
# `generate --cite-pasal-1` (opt-in, S24k): a definition cited as [Pasal 1], not by its
# number (S24i/S24j: [Pasal 10], [Pasal 1 ayat 7])
CITE_PASAL_1 = {
    "id": "Sitasi definisi dari kutipan berlabel [Pasal 1] sebagai [Pasal 1] saja, tanpa "
    "nomor definisinya: bukan [Pasal 1 ayat N] atau [Pasal N].",
    "en": "Cite a definition from the excerpt labelled [Pasal 1] as [Pasal 1] alone, without "
    "the definition's number: not [Pasal 1 ayat N] or [Pasal N].",
}
# `generate --calibrate-refusal` (opt-in, S24l): refuse only when no excerpt is on the
# question (S24f: the default refused 5 of 40 with the gold clause in its context)
CALIBRATE_REFUSAL = {
    "id": "Gunakan kalimat penolakan di bawah hanya jika tidak ada kutipan di dalam <context> "
    "yang membahas pertanyaan; jika ada, jawab dari kutipan yang membahasnya dan beri "
    "sitasinya.",
    "en": "Use the refusal line below only when no excerpt in <context> addresses the "
    "question; when one does, answer from the excerpts that do and cite them.",
}
# `generate --control-sentence` (opt-in, S24l): a true sentence of the same word count that says
# nothing about answering, refusing or citing, the placebo for a prompt test (S24k: one
# added sentence changed 37 of 70 answers)
CONTROL_SENTENCE = {
    "id": "Kutipan di dalam <context> disusun sesuai urutan yang dikembalikan oleh mesin "
    "pencarian, dan setiap kutipan dipisahkan dari kutipan yang ada di sebelahnya oleh satu "
    "baris kosong.",
    "en": "The excerpts in <context> are listed in the order in which the search returned "
    "them, and they are separated from one another by single blank lines.",
}


def system(
    lang: str,
    compare: bool = False,
    sentences: bool = False,
    cited: bool = False,
    pasal_1: bool = False,
    calibrate: bool = False,
    control: bool = False,
) -> str:
    """The system prompt: the default, plus each opt-in instruction before the refusal line."""
    extra = (
        [COMPARE[lang]] * compare
        + [SENTENCES[lang]] * sentences
        + [CITED_SENTENCES[lang]] * cited
        + [CITE_PASAL_1[lang]] * pasal_1
        + [CALIBRATE_REFUSAL[lang]] * calibrate
        + [CONTROL_SENTENCE[lang]] * control
    )
    return " ".join([_RULES[lang], *extra, _REFUSE[lang]])


SYSTEM = {lang: system(lang) for lang in REFUSAL}
SYSTEM_COMPARE = {lang: system(lang, compare=True) for lang in REFUSAL}


# The judge sees the system prompt too; these say what a good answer is, for both kinds of
# question (it isn't told which questions the law can answer).
CRITERIA = [
    "Answers the question from the excerpts in the context, in the question's language.",
    "Each statement carries the label of the excerpt that supports it, like [Pasal 20 ayat 2].",
    "If the context doesn't answer the question, the whole reply is the fixed refusal line "
    "from the system prompt; refusing when the context does answer it is a failure.",
]
DIMENSIONS = ["faithfulness", "helpfulness", "instruction_following"]

BRACKET = re.compile(r"\[([^\[\]]*)\]")
# "Pasal 46", "Pasal 46 ayat (1)", "Pasal 46 ayat 1 dan 2", "Pasal 46 ayat 1, 2 and 3", and a
# window's label "Pasal 10-15" (every article in it)
CITE = re.compile(
    r"Pasal\s+(\d+)(?:\s*[-\u2013]\s*(\d+))?"
    r"((?:\s+ayat\s+\(?\d+\)?)(?:\s*(?:,|dan|and)\s*\(?\d+\)?)*)?",
    re.IGNORECASE,
)
STRICT = re.compile(r"Pasal \d+(?:-\d+| ayat \d+)?")  # a window's label is exact too
MAX_SPAN = 20  # the widest window covers 13 articles; a wider "range" is two citations


@dataclass(frozen=True)
class Unanswerable:
    id: str
    lang: str
    question: str


def load_unanswerable(path: Path) -> list[Unanswerable]:
    rows = yaml.safe_load(path.read_text(encoding="utf-8"))["questions"]
    out = [Unanswerable(r["id"], r["lang"], r["question"]) for r in rows]
    bad = [u.id for u in out if u.lang not in REFUSAL]
    if bad:
        raise ValueError(f"{path}: unknown lang for {', '.join(bad)}")
    return out


def label(hit: Hit) -> str:
    """`Pasal 20 ayat (2)` -> `Pasal 20 ayat 2`, the form the answer must cite."""
    return re.sub(r"ayat \((\d+)\)", r"ayat \1", hit.citation)


def context(hits: Sequence[Hit]) -> str:
    parts = []
    for h in hits:
        lines = h.text.splitlines()
        # a clause chunk starts with a header line ("UU PDP Pasal 23 (BAB VI ...)"); the
        # label replaces it
        body = "\n".join(lines[1:]) if lines and lines[0].startswith("UU PDP ") else h.text
        parts.append(f"[{label(h)}]\n{body.strip()}")
    return "\n\n".join(parts)


def with_neighbours(hits: Sequence[Hit], clauses: Sequence[Chunk]) -> list[Hit]:
    """`generate --neighbours` (opt-in): every clause of each retrieved clause's article,
    each article once, in the order of its best-ranked hit, its clauses in the law's order.
    A clause that wasn't retrieved gets score 0 (only the order is used)."""
    retrieved = {(h.pasals, h.ayat): h for h in hits}
    out: list[Hit] = []
    for pasal in dict.fromkeys(p for h in hits for p in h.pasals):
        out += [
            retrieved.get((c.pasals, c.ayat)) or Hit(c.citation, c.pasals, c.ayat, c.text, 0.0)
            for c in clauses
            if c.pasals == (pasal,)
        ]
    return out


def case(
    id_: str,
    lang: str,
    question: str,
    hits: Sequence[Hit],
    tags: list[str],
    compare: bool = False,
    sentences: bool = False,
    cited: bool = False,
    pasal_1: bool = False,
    calibrate: bool = False,
    control: bool = False,
) -> dict[str, Any]:
    """One llm-evalkit case. Its automatic language check covers the answer's language."""
    return {
        "id": id_,
        "prompt": question,
        "language": lang,
        "system": system(lang, compare, sentences, cited, pasal_1, calibrate, control),
        "context": context(hits),
        "rubric": {"criteria": CRITERIA, "dimensions": DIMENSIONS},
        "tags": tags,
    }


def refused(answer: str) -> bool:
    """The answer is, or contains, a refusal line (either language's: a model may refuse in
    the wrong one, which the language check reports separately)."""
    norm = _words(answer)
    return any(_words(line) in norm for line in REFUSAL.values())


def _words(text: str) -> str:
    return " " + " ".join(re.findall(r"\w+", text.lower())) + " "


def citations(answer: str) -> tuple[list[tuple[int, int | None]], bool]:
    """Every (pasal, ayat) cited inside square brackets, in order, without repeats; and
    whether every bracket holds exactly one citation in the asked-for form."""
    cited: dict[tuple[int, int | None], None] = {}
    strict = True
    for inside in BRACKET.findall(answer):
        found = CITE.findall(inside)
        if not found:
            continue  # a bracket that isn't a citation, e.g. "[sic]"
        strict = strict and STRICT.fullmatch(inside.strip()) is not None
        for first, last, clauses in found:
            for pasal in _span(int(first), int(last or first)):
                for ayat in re.findall(r"\d+", clauses) or [None]:
                    cited[(pasal, int(ayat) if ayat else None)] = None
    return list(cited), strict


def _span(a: int, b: int) -> Sequence[int]:
    """The articles a citation `Pasal a-b` names (`a` alone when b == a)."""
    return range(a, b + 1) if a <= b <= a + MAX_SPAN else (a, b)


def exists(pasal: int, ayat: int | None, law: Mapping[int, set[int | None]]) -> bool:
    return pasal in law and (ayat is None or ayat in law[pasal])


def in_context(pasal: int, ayat: int | None, hits: Sequence[Hit]) -> bool:
    return any(
        pasal in h.pasals and (ayat is None or h.ayat is None or h.ayat == ayat) for h in hits
    )


def cite(pasal: int, ayat: int | None) -> str:
    return f"Pasal {pasal}" + (f" ayat {ayat}" if ayat is not None else "")


def definition_count(pasals: Sequence[Pasal]) -> int:
    """The number of numbered definitions in Pasal 1 (11 in UU PDP)."""
    text = "\n".join(a.text for p in pasals if p.number == 1 for a in p.ayat)
    return len(re.findall(r"^\d+\. ", text, re.MULTILINE))


def as_definitions(
    answer: str, cited: Sequence[tuple[int, int | None]], hits: Sequence[Hit], n: int
) -> tuple[list[tuple[int, int | None]], list[int]]:
    """S24i (docs/prereg-s24i-definition-citations.md): a bare `[Pasal N]`, 2 <= N <= n, is
    read as Pasal 1 (its definition N) when Pasal 1 was in the context and Pasal N was not.
    Only a single article counts: not one inside a range (`[Pasal 5-7]`), and not an N the
    answer also cites with a clause (`[Pasal 5 ayat 1]` shows the article is meant).
    Returns the citations, repeats dropped, and the Ns read so."""
    if not in_context(1, None, hits):
        return list(cited), []
    found = [m for inside in BRACKET.findall(answer) for m in CITE.findall(inside)]
    bare = {int(first) for first, last, clauses in found if not last and not clauses}
    ranged = {p for first, last, _ in found if last for p in _span(int(first), int(last))}
    skip = ranged | {p for p, a in cited if a is not None}
    read = [
        p
        for p, a in cited
        if a is None and p in bare and p not in skip and 2 <= p <= n
        if not in_context(p, None, hits)
    ]
    out = [(1, None) if a is None and p in read else (p, a) for p, a in cited]
    return list(dict.fromkeys(out)), read


def definition_starts(pasals: Sequence[Pasal]) -> list[str]:
    """Each Pasal 1 definition's line up to its first "adalah" ("10. Organisasi Internasional
    adalah"), in order: text found only in Pasal 1."""
    text = "\n".join(a.text for p in pasals if p.number == 1 for a in p.ayat)
    starts: list[str] = re.findall(r"^\d+\. .*?\badalah\b", text, re.MULTILINE)
    # starts[N - 1] must be definition N: a line without "adalah" would shift the rest
    if any(not s.startswith(f"{i}. ") for i, s in enumerate(starts, 1)):
        raise ValueError("Pasal 1's definitions aren't numbered 1, 2, ... with 'adalah'")
    return starts


def as_definition_clauses(
    cited: Sequence[tuple[int, int | None]], hits: Sequence[Hit], starts: Sequence[str]
) -> tuple[list[tuple[int, int | None]], list[int]]:
    """S24j (docs/prereg-s24j-definition-clauses.md): `Pasal 1 ayat N` read as Pasal 1 (its
    definition N) when definition N's start (`starts[N - 1]`) is in some shown chunk's text,
    whitespace collapsed. Returns the citations, repeats dropped, and the Ns read so."""
    shown = [" ".join(h.text.split()) for h in hits if 1 in h.pasals]
    read = [
        a
        for p, a in cited
        if p == 1 and a is not None and 1 <= a <= len(starts)
        if any(starts[a - 1] in t for t in shown)
    ]
    out = [(1, None) if p == 1 and a in read else (p, a) for p, a in cited]
    return list(dict.fromkeys(out)), read


def check(
    answer: str,
    hits: Sequence[Hit],
    law: Mapping[int, set[int | None]],
    gold: set[int] | None,
    definitions: int = 0,
    definition_starts: Sequence[str] = (),
) -> dict[str, Any]:
    """The deterministic checks on one answer.

    - valid: every citation names an article (and clause) that exists in the law
    - grounded: every citation was in the retrieved context (a window covers all the clauses
      of the articles in it; a clause chunk only its own clause; an article without clauses
      "covers" any clause number, so a citation can be grounded and still not valid)
    - gold_cited / citation_precision (answerable questions): some cited article is a gold
      article / the share of cited articles that are

    `definitions` (opt-in, S24i; 0, the default, is off): Pasal 1's definition count, for
    `as_definitions`; the row then also lists the Ns it read as definitions.
    `definition_starts` (opt-in, S24j; empty, the default, is off): for
    `as_definition_clauses`; the row then lists the Ns of `Pasal 1 ayat N` it read so.
    """
    cited, strict = citations(answer)
    read: list[int] = []
    read_clauses: list[int] = []
    if definitions:
        cited, read = as_definitions(answer, cited, hits, definitions)
    if definition_starts:
        cited, read_clauses = as_definition_clauses(cited, hits, definition_starts)
    articles = list(dict.fromkeys(p for p, _ in cited))
    row: dict[str, Any] = {
        "refused": refused(answer),
        "cited": [cite(p, a) for p, a in cited],
        "strict_format": strict,
        "valid": all(exists(p, a, law) for p, a in cited),
        "grounded": all(in_context(p, a, hits) for p, a in cited),
        **({"read_as_definition": read} if definitions else {}),
        **({"read_clause_as_definition": read_clauses} if definition_starts else {}),
    }
    if gold is not None:
        row["gold_cited"] = bool(set(articles) & gold)
        row["citation_precision"] = (
            sum(p in gold for p in articles) / len(articles) if articles else None
        )
    return row


def valid_gold_citation(row: Mapping[str, Any]) -> bool:
    """An answerable question answered (not refused), every citation existing in the law,
    and one of them a gold article: the S22 matrix's measure, and the gate's."""
    return bool(
        row["answerable"]
        and row.get("answer") is not None
        and not row["refused"]
        and row["valid"]
        and row.get("gold_cited")
    )


def clause_index(pasals: Sequence[Pasal]) -> dict[int, set[int | None]]:
    return {p.number: {a.number for a in p.ayat} for p in pasals}
