from __future__ import annotations

import re
from collections import Counter

import pytest

from pdp_rag_eval import law

from .conftest import TEXT


def test_all_76_articles_in_16_chapters(pasals: list[law.Pasal]) -> None:
    assert [p.number for p in pasals] == list(range(1, 77))
    assert len({p.bab for p in pasals}) == 16
    assert sum(len(p.ayat) for p in pasals) == 156
    assert pasals[0].bab_title == "KETENTUAN UMUM"
    assert pasals[75].ayat[0].text == "Undang-Undang ini mulai berlaku pada tanggal diundangkan."


def test_clauses_and_points(pasals: list[law.Pasal]) -> None:
    p20 = pasals[19]
    assert [a.number for a in p20.ayat] == [1, 2]
    assert p20.bagian == "Bagian Kedua Kewajiban Pengendali Data Pribadi"
    letters = [line[:2] for line in p20.ayat[1].text.splitlines()[1:]]
    assert letters == ["a.", "b.", "c.", "d.", "e.", "f."]  # the corrected numbering
    assert p20.citation(2) == "Pasal 20 ayat (2)"
    assert pasals[4].ayat[0].number is None  # Pasal 5 has no numbered clauses


def test_the_corrections_are_applied(pasals: list[law.Pasal]) -> None:
    assert (
        "c. kewarganegaraan;" in pasals[3].ayat[2].text
    )  # Pasal 4 ayat (3), missing on Wikisource
    assert "d. pemenuhan pelindungan kepentingan vital" in pasals[19].ayat[1].text
    [point9] = [line for line in pasals[0].ayat[0].text.splitlines() if line.startswith("9. ")]
    assert point9.endswith("dan/atau luar negeri.")  # one point again, not two lines
    assert "mengajukan keberatan atas tindakan pengambilan keputusan" in pasals[9].ayat[0].text


def test_every_correction_matches_exactly_once() -> None:
    text = TEXT.read_text(encoding="utf-8")
    for fix in law.corrections():
        old = "\n".join(map(str, fix["wikisource_lines"])) + "\n"  # type: ignore[call-overload]
        assert text.count("\n" + old) == 1, fix["pasal"]


def test_a_stale_correction_is_an_error() -> None:
    fix = {"pasal": 99, "wikisource_lines": ["not in the text"], "corrected_lines": ["x"]}
    with pytest.raises(ValueError, match="Pasal 99 matches 0 times"):
        law.apply_corrections("Pasal 1\nsomething\n", [fix])


def test_missing_articles_are_an_error() -> None:
    # Pasal 5 has no numbered clauses, so Pasal 6's lines join it without breaking that check.
    text = TEXT.read_text(encoding="utf-8").replace("\nPasal 6\n", "\nPasal enam\n")
    with pytest.raises(ValueError, match="expected Pasal 1-76 in order"):
        law.parse(text)


def test_the_closing_formula_is_not_an_article(pasals: list[law.Pasal]) -> None:
    words = Counter(w for p in pasals for a in p.ayat for w in a.text.split())
    assert words["Disahkan"] == 0
    assert "Agar setiap orang" not in pasals[-1].ayat[0].text


def test_clause_numbers_must_run_from_one() -> None:
    text = TEXT.read_text(encoding="utf-8").replace(
        "\n(2) Dasar pemrosesan", "\n(3) Dasar pemrosesan"
    )
    with pytest.raises(ValueError, match=r"Pasal 20: clauses numbered \[1, 3\], not 1..n"):
        law.parse(text)


# A point run into the one before it: text after a semicolon that is more than the list's
# closing "dan", "atau" or "dan/atau", or another point's or clause's marker inside a line.
RUN_IN = re.compile(
    r";\s*(?!(?:dan|atau|dan/atau)$)\S|[;:.,] (?:[a-z]|\d{1,2})\. \w|[;:.,] \(\d+\) \w"
)
MARKER = re.compile(r"^(?:\(\d+\)|[a-z]\.|\d+\.) ")


def _run_ins(lines: list[str]) -> list[str]:
    return [line for line in lines if RUN_IN.search(MARKER.sub("", line))]


def test_no_point_runs_into_another(pasals: list[law.Pasal]) -> None:
    # The transcription has exactly one (Pasal 20 ayat (2) c and d); the corrections leave none.
    [raw] = _run_ins(TEXT.read_text(encoding="utf-8").splitlines())
    assert raw.startswith("c. pemenuhan kewajiban hukum")
    assert raw.endswith("pemenuhan pelindungan kepentingan vital Subjek Data Pribadi;")
    assert _run_ins([line for p in pasals for a in p.ayat for line in a.text.splitlines()]) == []
    shapes = ["a. x;d. y", "a. x. d. y", "a. x, d. y", "a. x. (3) Dalam", "a. x; dan", "b. x; atau"]
    assert _run_ins(shapes) == shapes[:4]


def test_point_9_of_pasal_1_is_one_line_without_a_correction() -> None:
    assert all(fix["pasal"] != 1 for fix in law.corrections())
    text = TEXT.read_text(encoding="utf-8")
    assert "dan/atau Anggaran Pendapatan dan Belanja Daerah, atau organisasi" in text


@pytest.mark.parametrize("heading", ["Bagian Kesatu", "Bagian Kedua Belas", "Bagian Kedua Puluh"])
def test_bagian_headings(heading: str) -> None:
    assert law.BAGIAN.match(heading)
    assert not law.BAGIAN.match(heading + " tentang sesuatu")


def _gaps(lines: list[str]) -> list[str]:
    """Point markers out of sequence in one clause: letters run a, b, c...; numbers run 1, 2,
    3... and start again under each letter (Pasal 2 ayat (1) b has points 1 and 2)."""
    letter, number, gaps = "`", 0, []  # "`" is the character before "a"
    for line in lines:
        if m := re.match(r"([a-z])\. ", line):
            if m[1] != chr(ord(letter) + 1):
                gaps.append(line)
            letter, number = m[1], 0
        elif m := re.match(r"(\d+)\. ", line):
            if int(m[1]) != number + 1:
                gaps.append(line)
            number = int(m[1])
    return gaps


def test_points_run_without_gaps(pasals: list[law.Pasal]) -> None:
    # Pasal numbers 1..76 and ayat numbers (1)..(n) are checked by law.parse itself.
    assert all(_gaps(a.text.splitlines()[1:]) == [] for p in pasals for a in p.ayat)
    shapes = ["a. x", "c. y", "1. z", "3. w", "d. v", "2. u"]
    assert _gaps(shapes) == ["c. y", "3. w", "2. u"]
