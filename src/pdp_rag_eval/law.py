"""The law as a structure: chapters (BAB), sections (Bagian), articles (Pasal) and their
clauses (ayat), parsed from the text `source.html_to_text` writes.

The text is one heading, ayat or point per line:

    BAB IV
    HAK SUBJEK DATA PRIBADI
    Pasal 5
    Subjek Data Pribadi berhak ...
    Pasal 20
    (1) Pengendali Data Pribadi wajib ...
    (2) Dasar pemrosesan ... meliputi:
    a. persetujuan ...

An article without numbered clauses has one clause with no number. Points ("a.", "1.")
belong to the clause above them. The preamble (Menimbang, Mengingat) and the closing
formula are not articles and are left out.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path

PASAL = re.compile(r"^Pasal (\d+)$")
BAB = re.compile(r"^BAB ([IVXL]+)$")
BAGIAN = re.compile(r"^Bagian Ke[a-z]+(?: (?:Belas|Puluh))?$")  # Kesatu ... Kedua Belas ...
PARAGRAF = re.compile(r"^Paragraf \d+$")
AYAT = re.compile(r"^\((\d+)\) ")
CLOSING = ("Agar setiap orang mengetahuinya", "Disahkan di")
ARTICLES = 76  # UU No. 27 Tahun 2022 has 76 articles


@dataclass(frozen=True)
class Ayat:
    number: int | None  # None: the article has no numbered clauses
    text: str  # the clause and its points, one per line, without the "(n)" marker


@dataclass(frozen=True)
class Pasal:
    number: int
    bab: str  # "III"
    bab_title: str  # "HAK SUBJEK DATA PRIBADI"
    bagian: str | None  # "Bagian Kedua Kewajiban Pengendali Data Pribadi", if any
    ayat: tuple[Ayat, ...] = field(default=())

    def citation(self, ayat: int | None = None) -> str:
        return f"Pasal {self.number}" + (f" ayat ({ayat})" if ayat is not None else "")


def apply_corrections(text: str, corrections: list[dict[str, object]]) -> str:
    """Fix the transcription's known structural errors: each correction replaces exact
    lines with corrected ones, and must match exactly once (a fix that no longer applies
    is an error, not a silent no-op)."""
    for fix in corrections:
        old = "\n".join(map(str, fix["wikisource_lines"])) + "\n"  # type: ignore[call-overload]
        new = "\n".join(map(str, fix["corrected_lines"])) + "\n"  # type: ignore[call-overload]
        hits = text.count("\n" + old)
        if hits != 1:
            raise ValueError(f"correction for Pasal {fix['pasal']} matches {hits} times, not once")
        text = text.replace("\n" + old, "\n" + new)
    return text


def corrections() -> list[dict[str, object]]:
    path = files("pdp_rag_eval") / "corrections.json"
    return list(json.loads(path.read_text(encoding="utf-8")))


def parse(text: str) -> list[Pasal]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    pasals: list[Pasal] = []
    bab = bab_title = ""
    bagian: str | None = None
    current: dict[str, object] | None = None
    clauses: list[tuple[int | None, list[str]]] = []

    def close() -> None:
        nonlocal current, clauses
        if current is not None:
            numbers = [n for n, _ in clauses]
            if numbers != [None] and numbers != list(range(1, len(numbers) + 1)):
                raise ValueError(f"Pasal {current['number']}: clauses numbered {numbers}, not 1..n")
            ayat = tuple(Ayat(n, "\n".join(body)) for n, body in clauses)
            pasals.append(Pasal(ayat=ayat, **current))  # type: ignore[arg-type]
        current, clauses = None, []

    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith(CLOSING):
            break
        if m := BAB.match(line):
            close()
            bab, bab_title, bagian = m[1], lines[i + 1], None
            i += 2
            continue
        if BAGIAN.match(line):
            close()
            bagian = f"{line} {lines[i + 1]}"
            i += 2
            continue
        if PARAGRAF.match(line):
            close()
            i += 2  # its title; the article keeps its Bagian
            continue
        if m := PASAL.match(line):
            close()
            current = {"number": int(m[1]), "bab": bab, "bab_title": bab_title, "bagian": bagian}
            i += 1
            continue
        if current is not None:
            if m := AYAT.match(line):
                clauses.append((int(m[1]), [line[m.end() :]]))
            elif clauses:
                clauses[-1][1].append(line)
            else:
                clauses.append((None, [line]))
        i += 1
    close()
    numbers = [p.number for p in pasals]
    if numbers != list(range(1, ARTICLES + 1)):
        raise ValueError(
            f"expected Pasal 1-{ARTICLES} in order, got {len(numbers)}: {numbers[:5]}..."
        )
    return pasals


def load(path: Path) -> list[Pasal]:
    """The articles of the saved text, with the known corrections applied."""
    return parse(apply_corrections(path.read_text(encoding="utf-8"), corrections()))
