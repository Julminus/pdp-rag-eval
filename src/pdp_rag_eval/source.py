"""The text of UU No. 27 Tahun 2022 (Indonesia's Personal Data Protection Law, "UU PDP").

The official copy is a scanned PDF (JDIH BPK); its text layer is OCR with many errors
("pernmsesan", "pedanjian"). Indonesian Wikisource has a proofread transcription of the same
scan, so the text comes from there, through the MediaWiki API, as HTML. Statutes are not
protected by copyright in Indonesia (UU No. 28 Tahun 2014 tentang Hak Cipta, Pasal 42).

The HTML keeps the legal numbering in its lists, not in the text: an ayat is an
`<ol class="parentheses-number">` whose counter says its number, and a list of points is an
`<ol class="PUU-nomor" type="a" start=...>` (letters) or `type="1"` (numbers).
`html_to_text` turns that back into the numbering a reader sees: "(2) ...", "a. ...", "1. ...".
"""

from __future__ import annotations

import json
import re
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

PAGE = "Undang-Undang_Republik_Indonesia_Nomor_27_Tahun_2022"
API = "https://id.wikisource.org/w/api.php?action=parse&page={page}&prop=text|revid&format=json&formatversion=2"
START = "UNDANG-UNDANG REPUBLIK INDONESIA"  # the law begins here; before it is Wikisource's header
END = "Lihat pula"  # Wikisource's own links after the law
VOID = frozenset({"area", "br", "col", "embed", "hr", "img", "input", "link", "meta", "wbr"})


def fetch_html(page: str = PAGE) -> tuple[str, int]:
    """The rendered page and its revision id."""
    request = urllib.request.Request(
        API.format(page=page), headers={"User-Agent": "pdp-rag-eval (portfolio project)"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)["parse"]
    return data["text"], int(data["revid"])


class _Converter(HTMLParser):
    """HTML to plain lines, with list items numbered as the law numbers them."""

    BLOCK = frozenset(
        {"p", "div", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "table", "li", "ol"}
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.lists: list[dict[str, int | str]] = []  # one per open <ol> or <ul>
        # Inside an element whose text isn't part of the law: its tag, and how deep in
        # nested elements of that same tag we are (only that tag is counted, so void and
        # implicitly closed tags inside it can't throw the count off).
        self.skip_tag: str | None = None
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        if self.skip_tag is not None:
            self.skip_depth += tag == self.skip_tag
            return
        if tag in ("style", "script") or "ws-noexport" in a.get("class", ""):
            if tag not in VOID:  # a void element has no text and no end tag to wait for
                self.skip_tag, self.skip_depth = tag, 1
            return
        if tag == "ol":
            self.lists.append(self._list_kind(a))
        elif tag == "ul":
            self.lists.append({"kind": "bullet", "next": 1})
        elif tag == "li" and self.lists:
            current = self.lists[-1]
            n = int(current["next"])
            current["next"] = n + 1
            self.out.append("\n" + self._marker(str(current["kind"]), n) + " ")
            return
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.skip_tag is not None:
            if tag == self.skip_tag:
                self.skip_depth -= 1
                if self.skip_depth == 0:
                    self.skip_tag = None
            return
        if tag in ("ol", "ul") and self.lists:
            self.lists.pop()
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data: str) -> None:
        # A newline inside an element's text is just whitespace in HTML (Pasal 1 point 9
        # has one); lines come from the tags.
        if self.skip_tag is None:
            self.out.append(re.sub(r"\s", " ", data))  # CR LF and Unicode breaks too

    @staticmethod
    def _list_kind(a: dict[str, str]) -> dict[str, int | str]:
        cls, typ = a.get("class", ""), a.get("type", "")
        if "parentheses-number" in cls:
            m = re.search(r"counter-set:\s*list\s+(\d+)", a.get("style", ""))
            # The page's CSS resets this counter per list and ignores start=, as a browser does.
            return {"kind": "ayat", "next": int(m[1]) + 1 if m else 1}
        start = int(a.get("start") or 1)
        if typ == "a" or "lower-alpha" in a.get("style", ""):
            return {"kind": "alpha", "next": start}
        return {"kind": "number", "next": start}

    @staticmethod
    def _marker(kind: str, n: int) -> str:
        if kind == "ayat":
            return f"({n})"
        if kind == "alpha":
            return f"{chr(ord('a') + n - 1)}."
        if kind == "bullet":
            return "-"
        return f"{n}."


def html_to_text(html: str) -> str:
    """The law's text, one heading, ayat or point per line, numbering restored."""
    conv = _Converter()
    conv.feed(html)
    text = "".join(conv.out).replace("​", "").replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    text = "\n".join(line for line in lines if line)
    start, end = text.find(START), text.rfind(END)
    if start < 0:
        raise ValueError(f"{START!r} not found: is this the law's page?")
    return text[start : end if end > start else None].strip() + "\n"


def save(path: Path, page: str = PAGE) -> int:
    """Fetch, convert and write the text; returns the revision id it came from."""
    html, revid = fetch_html(page)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html_to_text(html), encoding="utf-8", newline="\n")
    return revid
