"""S24s: S24o's check (`support`) with more shown to the judge. S24p's and S24r's post hoc
readings found the judge passing a clause cited for a part of the question it isn't about, and
faulting a clause for a part another citation covers: it sees one clause at a time and can't
tell which part each citation is for. Here, for each cited clause, the judge is also shown the
text of the other clauses the same answer cites, and of the clauses the cited clause itself
refers to ("sebagaimana dimaksud dalam Pasal 65 ayat (1)", "... pada ayat (2)").

The question is S24o's, word for word: the same verdict definitions and the same closing
request (`support.prompt`'s text). The system prompt is S24o's with only what the new tags
need added (VERSIONS). Everything else is `support`'s: one request per citation, the same
verdicts, flag, parsing and isolation. `support.py` itself is left as S24o registered it.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from evalkit.judge.core import Judge
from evalkit.prompts import Prompt

from pdp_rag_eval import generate, support
from pdp_rag_eval.law import Pasal
from pdp_rag_eval.support import _quote, excerpt, flag, parse

# scripts/citation_support.py reads these from whichever check module it runs
from pdp_rag_eval.support import citing as citing
from pdp_rag_eval.support import isolate as isolate

Clause = tuple[int, int | None]

# A reference in the law's text: "sebagaimana dimaksud dalam|pada" and the run of article,
# clause and point numbers after it ("Pasal 67 dan Pasal 68", "ayat (2) huruf d").
REFERENCE = re.compile(
    r"sebagaimana dimaksud (?:dalam|pada) ((?:Pasal \d+|ayat \(\d+\)|huruf [a-z]\b|dan|atau"
    r"|sampai dengan|,| )+)"
)
PART = re.compile(r"Pasal (\d+)|ayat \((\d+)\)")

_V1 = (
    support.SYSTEM.replace(
        "and that excerpt's text from the law.",
        "and that excerpt's text from the law. You may also get, for context only, the text of "
        "the clauses the excerpt refers to and of the other excerpts the same answer cites.",
        1,
    ).replace(
        "<question>, <answer>, <cited_as> and <excerpt>",
        "<question>, <answer>, <cited_as>, <excerpt>, <referenced> and <other_cited>",
        1,
    )
    + '\n- <referenced> holds the clauses the excerpt refers to ("sebagaimana dimaksud ..."): '
    "read the excerpt with them. <other_cited> holds the other excerpts the answer cites: use "
    "them only to see which part of the answer each excerpt is cited for. Neither is judged, "
    "and neither makes this excerpt support what it doesn't say itself."
)

# name -> system prompt; development history, in order. The closing request is S24o's.
VERSIONS: dict[str, str] = {"v1": _V1}
FROZEN = "v1"


def references(pasal: int, text: str) -> list[Clause]:
    """The clauses a clause's text refers to, in order, each once: "pada ayat (2)" is a clause
    of the same article, "dalam Pasal 8" a whole article, a point ("huruf d") its clause.
    shortcut: a range ("Pasal 6 sampai dengan Pasal 11") is skipped, not expanded (six whole
    articles would swamp the prompt); one level only (a referenced clause's own references
    are not followed)."""
    out: list[Clause] = []
    for run in REFERENCE.findall(text):
        if "sampai dengan" in run:
            continue
        current, after_pasal = pasal, False
        for number, ayat in PART.findall(run):
            if number:
                current, after_pasal = int(number), True
                out.append((current, None))
            else:
                if after_pasal:
                    out.pop()  # "Pasal 65 ayat (1)": the clause, not the article
                out.append((current, int(ayat)))
                after_pasal = False
    return list(dict.fromkeys(out))


def covered(clause: Clause, shown: Sequence[Clause]) -> bool:
    """`clause` is already in the prompt: shown itself, or inside a whole article shown."""
    return any(s == clause or (s[0] == clause[0] and s[1] is None) for s in shown)


def context(
    cited: Clause, answer_cites: Sequence[Clause], law: Mapping[int, Pasal]
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(referenced, other cited) for one citation: (label, text) pairs from the law. Other
    cited: every other clause the answer cites that the law has, in the answer's order.
    Referenced: the clauses the cited clause's text refers to, unless already shown."""
    others = [(c, t) for c in answer_cites if c != cited and (t := excerpt(*c, law)) is not None]
    text = excerpt(*cited, law) or ""
    shown = [cited, *(c for c, _ in others)]
    referenced = [
        (c, t)
        for c in references(cited[0], text)
        if not covered(c, shown) and (t := excerpt(*c, law)) is not None
    ]
    return (
        [(generate.cite(*c), t) for c, t in referenced],
        [(generate.cite(*c), t) for c, t in others],
    )


def _block(tag: str, items: Sequence[tuple[str, str]]) -> str:
    body = "\n\n".join(f"[{label}]\n{_quote(text)}" for label, text in items)
    return f"<{tag}>\n{body}\n</{tag}>"


def prompt(
    question: str,
    answer: str,
    brackets: Sequence[str],
    label: str,
    text: str,
    referenced: Sequence[tuple[str, str]] = (),
    others: Sequence[tuple[str, str]] = (),
    version: str = FROZEN,
) -> Prompt:
    """S24o's prompt (`support.prompt`), with <referenced> and <other_cited> (when there are
    any) between the excerpt and S24o's closing request, and this version's system prompt."""
    base = support.prompt(question, answer, brackets, label, text)
    head, tag, ask = base.user.rpartition("</excerpt>\n\n")  # _quote: no other "</excerpt>"
    blocks = (("referenced", referenced), ("other_cited", others))
    middle = "".join(f"{_block(t, items)}\n\n" for t, items in blocks if items)
    return Prompt(system=VERSIONS[version], user=head + tag + middle + ask)


def requests(
    question: str, answer: str, law: Mapping[int, Pasal], version: str = FROZEN
) -> list[tuple[str, list[str], Prompt | None]]:
    """As `support.requests`, with this module's prompt."""
    if generate.refused(answer):
        return []
    cites = citing(answer)
    all_cited = [c for c, _ in cites]
    out = []
    for (pasal, ayat), brackets in cites:
        label = generate.cite(pasal, ayat)
        text = excerpt(pasal, ayat, law)
        sent = None
        if text is not None:
            referenced, others = context((pasal, ayat), all_cited, law)
            sent = prompt(question, answer, brackets, label, text, referenced, others, version)
        out.append((label, brackets, sent))
    return out


async def check(
    judge: Judge,
    question: str,
    answer: str,
    law: Mapping[int, Pasal],
    version: str = FROZEN,
) -> dict[str, Any]:
    """As `support.check` (the same rows, flags and failure handling), with this module's
    prompt."""
    if generate.refused(answer):
        return {"flag": "refused", "citations": []}
    rows: list[dict[str, Any]] = []
    for label, brackets, sent in requests(question, answer, law, version):
        row: dict[str, Any] = {"cite": label, "cited_as": brackets}
        if sent is None:
            row |= {"verdict": "not_supported", "reason": "no such clause in the law"}
            rows.append(row | {"by": "check"})
            continue
        asked = await judge.ask(sent, parse, label=label)
        if asked.value is None and len(asked.replies) == asked.reasks:
            raise RuntimeError(f"judge request failed ({label}): {asked.error}")
        if asked.value is None:
            row |= {"verdict": "error", "reason": asked.error}
        else:
            row |= asked.value
        row |= {
            "by": "judge",
            "reasks": asked.reasks,
            "input_tokens_total": asked.input_tokens,
            "replies": asked.replies,
        }
        rows.append(row)
    return {"flag": flag(rows) if rows else "no_citation", "citations": rows}
