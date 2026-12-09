from __future__ import annotations

import pytest

from pdp_rag_eval import source

# The shapes Wikisource uses, cut down: a heading, an article whose clauses are
# counter-numbered lists (one clause per list), lettered points that start mid-alphabet,
# numbered points, and the page-number spans that must not leak into the text.
HTML = """
<div>Undang-Undang Republik Indonesia Nomor 27 Tahun 2022 (header Wikisource adds)</div>
<p>UNDANG-UNDANG REPUBLIK INDONESIA</p>
<div class="center"><b>Pasal 20</b></div>
<ol class="parentheses-number" style="counter-set: list 0"><li>Clause one.</li></ol>
<span class="pagenum ws-pagenum"><span class="pagenum-inner ws-noexport">&#8203;11</span></span>
<ol class="parentheses-number" style="counter-set: list 1"><li>Clause two:
<ol class="PUU-nomor" type="a" start="1"><li>first;</li><li>second;</li></ol></li></ol>
<ol class="PUU-nomor" type="a" start="3"><li>third, after a page break;</li></ol>
<ol class="PUU-nomor" type="1" start="1"><li>one</li><li>two</li></ol>
<ol style="list-style-type:lower-alpha;"><li>styled letter</li></ol>
<style>.x{color:red}</style><script>var x = 1;</script>
<h2>Lihat pula</h2><p>Wikisource's own links</p>
"""


def test_numbering_comes_back() -> None:
    text = source.html_to_text(HTML)
    assert text.splitlines() == [
        "UNDANG-UNDANG REPUBLIK INDONESIA",
        "Pasal 20",
        "(1) Clause one.",
        "(2) Clause two:",
        "a. first;",
        "b. second;",
        "c. third, after a page break;",
        "1. one",
        "2. two",
        "a. styled letter",
    ]


def test_not_the_law() -> None:
    with pytest.raises(ValueError, match="not found"):
        source.html_to_text("<p>something else</p>")


def test_save_writes_the_text(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(source, "fetch_html", lambda page=source.PAGE: (HTML, 42))
    out = tmp_path / "sub" / "law.txt"
    assert source.save(out) == 42
    assert out.read_text(encoding="utf-8").startswith(
        "UNDANG-UNDANG REPUBLIK INDONESIA\nPasal 20\n"
    )


def test_a_newline_inside_text_is_a_space() -> None:
    # Pasal 1 point 9 has one inside its <li>; a browser shows one line, and so must we.
    html = '<p>UNDANG-UNDANG REPUBLIK INDONESIA</p><ol class="PUU-nomor" type="1" start="9"><li>first half\nsecond half</li></ol>'
    assert source.html_to_text(html).splitlines()[1] == "9. first half second half"


@pytest.mark.parametrize(
    "hidden",
    [
        '<span class="ws-noexport">11<wbr>12</span>',  # a void tag inside a hidden element
        '<span class="ws-noexport"><span>nested</span>11</span>',  # a nested same tag
        '<div class="ws-noexport">a</p>11</div>',  # a stray end tag inside it
        '<img class="ws-noexport" src="x.png">',  # a void element with the class
    ],
)
def test_hidden_elements_hide_exactly_themselves(hidden: str) -> None:
    html = f"<p>UNDANG-UNDANG REPUBLIK INDONESIA</p>{hidden}<p>Pasal 1</p>"
    assert source.html_to_text(html).splitlines() == ["UNDANG-UNDANG REPUBLIK INDONESIA", "Pasal 1"]


def test_ayat_lists_count_from_one_without_a_counter_and_bullets_stay_bullets() -> None:
    # The page's CSS resets the clause counter per list and ignores start=, like a browser.
    html = (
        "<p>UNDANG-UNDANG REPUBLIK INDONESIA</p>"
        '<ol class="parentheses-number" start="3"><li>a clause</li></ol>'
        '<ol class="PUU-nomor" type="a"><li>x<ul><li>bullet</li></ul></li><li>y</li></ol>'
    )
    assert source.html_to_text(html).splitlines()[1:] == [
        "(1) a clause",
        "a. x",
        "- bullet",
        "b. y",
    ]


def test_any_line_break_inside_text_is_a_space() -> None:
    html = "<p>UNDANG-UNDANG REPUBLIK INDONESIA</p><p>a\r\nb\u2028c</p>"
    assert source.html_to_text(html).splitlines()[1] == "a b c"
