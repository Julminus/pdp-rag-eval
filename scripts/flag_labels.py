"""S24u: a person labels the citations of a blinded sample of S24s's answers, and the
registered analysis compares the citation check's flags with those labels. The rule is
docs/prereg-s24u-flag-labels.md.

    uv run python scripts/flag_labels.py power                # no labels, no model
    uv run python scripts/flag_labels.py page --out ../labels-for-ahmad/pdp-flags-check.html
    uv run python scripts/flag_labels.py lock <sheet.csv>     # after the labelling
    git add docs/results/flag-labels-s24u/sheet.csv && git commit && git push
    uv run python scripts/flag_labels.py analyse              # only on the committed copy

`page` draws the sample (seeded, from S24s's saved answers and the check's flags, which the
page never shows), writes the offline page and checks the key (which answer each page item
is, its stratum, the planted controls) against KEY_SHA256. `lock` refuses anything but a
complete sheet from that page and copies it into the repository, once. `analyse` reads only
that copy, once git shows it committed alone and pushed, and only while this code is as it
was at that commit. No model is run.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

import citation_support as cs

from pdp_rag_eval import generate, support, support_s24s

ROOT = cs.ROOT
OUT = Path("docs/results/flag-labels-s24u")
KEY = OUT / "key.json"
SHEET_COPY = OUT / "sheet.csv"
RESULT = OUT / "result.json"
PREREG = "docs/prereg-s24u-flag-labels.md"
TEMPLATE = Path(__file__).with_name("flag_labels.html")
SLOT = "__DATA__"
# S24s's two arms, the same 426 answers: the primary check ("more shown") and S24o's check
ARMS = {
    "shown": "docs/results/citation-support-s24s/answers.json",
    "original": "docs/results/citation-support-s24s-original/answers.json",
}
# SHA-256 of each arm's "answers" list as sorted JSON: the verdicts are the published ones
ARMS_SHA256 = {
    "shown": "db0b16445bc3dd6f3ff489ee720d4f61363e862d02711f668d70fc7ed2c8f7fe",
    "original": "e8a3ee3efe0e84fb788df58b727d4a7b814a565da54cf24d21d9f67d977fa698",
}
SEED = 20261220  # the sample and the page order
# The controls get their own seed, so the sample doesn't depend on them. An earlier draw
# (with SEED, before the post hoc stratum existed) planted Pasal 54, the protection officer's
# monitoring duties, on an answer about a controller supervising its processors: too near the
# topic for a control. So they were given this seed, and the six it draws were read before the
# page was made: each planted clause is about something else (prereg section 2).
CONTROL_SEED = 20261221
# answers drawn per stratum: the 40 Claude read post hoc (oversampled, so that reading can be
# checked), then the rest by the primary's flag
SAMPLE = {"post hoc": 12, "flagged": 14, "not flagged": 34}
CONTROLS, CONTROL_PASS = 6, 5  # planted swapped citations; at least 5 marked not supported
MIN_GAP = 10  # a planted article is at least this far from the original and every gold one
RECALL_BAR = Fraction(11, 15)  # S24o's catch bar, as a share
FALSE_ALARM_BAR = Fraction(1, 10)  # S24o's flag bar: at most 10% of the good answers
MIN_SIDE = 8  # answers marked each way, or no reading
DRAWS = 20_000  # posterior draws for the intervals
HEADER = ["item_id", "verdict", "note", "page_sha256"]
VERDICTS = ("supported", "not_supported", "unsure")
PAGE_SHA256 = "15d29f9a311066666a12297be52cdb862c11da82f4a2f49fe4ebe290aad9201e"
KEY_SHA256 = "540a94f06b772584cdb7804d12152c8383401775935c984ff043680737505129"
# Claude's post hoc reading of S24s's answers (README, "More shown to the judge", post hoc
# paragraph; not blind): the flags on fully correct answers, the misses, and the flags only
# S24o's check raised. "real error" and "miss" mean the citation doesn't support the
# statement, "false alarm" that it does; "borderline" is neither.
_GEN = {
    "mistral": "mistral-7b",
    "aya": "aya-expanse-8b",
    "granite": "granite3.3-8b",
    "phi4": "phi4-mini-3.8b",
}
_READ = {
    "real error": "mistral id-23, aya en-22, aya ho-en-08, aya en-24, granite en-24, "
    "granite en-20, granite id-26, mistral ho-id-13, phi4 id-08, granite id-06, "
    "granite ho-id-20, mistral ho-en-20, aya en-21, granite id-23",
    "false alarm": "mistral id-13, mistral en-06, mistral ho-en-04, mistral ho-en-16, "
    "granite id-10, phi4 en-05, mistral ho-id-04, aya ho-id-16, phi4 ho-id-17, "
    "granite ho-en-19, phi4 ho-en-19, aya id-18, phi4 id-24",
    "borderline": "mistral id-25, granite en-30, granite ho-en-12, phi4 ho-en-12, phi4 id-19",
    "miss": "aya en-02, granite en-07, phi4 id-17, phi4 ho-id-14, aya id-27",
}
# ho-en-10 "by three generators": a real error each (right conclusion, wrong clause)
POST_HOC = {
    f"new-answers-s24s/{_GEN[g]}.json {q}": reading
    for reading, names in _READ.items()
    for g, q in (n.split() for n in names.split(", "))
} | {f"new-answers-s24s/{_GEN[g]}.json ho-en-10": "real error" for g in ("aya", "granite", "phi4")}
EXPECTED = {"real error": "not_supported", "miss": "not_supported", "false alarm": "supported"}
SIMPLE = re.compile(r"\[Pasal (\d+)(?: ayat (\(?)(\d+)(\)?))?\]")


class SheetError(ValueError):
    """The sheet is not a complete, valid labelling of this page: nothing is analysed."""


def sha256(data: Any) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def arm(name: str) -> list[dict[str, Any]]:
    """An arm's saved answers, checked against the pinned hash."""
    rows: list[dict[str, Any]] = json.loads((ROOT / ARMS[name]).read_text(encoding="utf-8"))[
        "answers"
    ]
    if (found := sha256(rows)) != ARMS_SHA256[name]:
        raise SystemExit(f"{ARMS[name]}: hashes to {found}, not the pinned {ARMS_SHA256[name]}")
    return rows


def key_of(a: Mapping[str, Any]) -> str:
    return f"{a['files'][0]} {a['id']}"  # as S24s's summary names an answer


def population(rows: Iterable[Mapping[str, Any]]) -> dict[str, list[str]]:
    """The answers the check's judge decided (at least one citation, every citation judged:
    none of a clause the law lacks, which the code settles), in SAMPLE's strata: the ones
    Claude read post hoc, then the others by the primary's flag."""
    out: dict[str, list[str]] = {s: [] for s in SAMPLE}
    for a in rows:
        if a["citations"] and all(c["by"] == "judge" for c in a["citations"]):
            k = key_of(a)
            stratum = (
                "post hoc"
                if k in POST_HOC
                else "flagged"
                if a["flag"] == "not_supported"
                else "not flagged"
            )
            out[stratum].append(k)
    return {k: sorted(v) for k, v in out.items()}


def show(pasal: int, ayat: int | None) -> str:
    return f"Pasal {pasal}" + (f" ayat ({ayat})" if ayat is not None else "")


def pretty(label: str) -> str:
    """generate.cite's "Pasal 5 ayat 2" as the law writes it, "Pasal 5 ayat (2)"."""
    return re.sub(r"ayat (\d+)", r"ayat (\1)", label)


def control_ok(a: Mapping[str, Any], gold: Mapping[str, Any]) -> bool:
    """Can carry a planted citation: an answerable question, one citation, every bracket
    holding it plain ("[Pasal 5]", "[Pasal 5 ayat (2)]") and not a link's text ("[...](url)"),
    the article named nowhere else ("Pasal 5", "Article 5")."""
    if a["id"] not in gold or len(a["citations"]) != 1:
        return False
    brackets = a["citations"][0]["cited_as"]
    if not all(SIMPLE.fullmatch(b) for b in brackets) or any(
        f"{b}(" in a["answer"] for b in brackets
    ):
        return False
    rest = a["answer"]
    for b in brackets:
        rest = rest.replace(b, "")
    pasal = SIMPLE.fullmatch(brackets[0]).group(1)  # type: ignore[union-attr]
    return re.search(rf"(?:Pasal|Article)\s+{pasal}\b", rest) is None


def plant(answer: str, brackets: Sequence[str], new: tuple[int, int | None]) -> str:
    """The answer with every bracket of its one citation pointing at `new`, written the way
    the answer writes it ("ayat 2" or "ayat (2)")."""
    for b in dict.fromkeys(brackets):
        m = SIMPLE.fullmatch(b)
        assert m is not None
        pasal, ayat = new
        open_, close = m.group(2) or "", m.group(4) or ""
        answer = answer.replace(
            b, f"[Pasal {pasal}" + (f" ayat {open_}{ayat}{close}" if ayat is not None else "") + "]"
        )
    return answer


def draw(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The seeded sample and controls: page id -> what it is. Uses the flags only to stratify;
    the controls come from the answers not drawn."""
    rng = random.Random(SEED)
    pop = population(rows)
    by_key = {key_of(a): a for a in rows}
    gold = cs.golds()
    law = cs.load_law()
    picked = {s: rng.sample(pop[s], n) for s, n in SAMPLE.items()}
    taken = {k for ks in picked.values() for k in ks}
    # controls answer questions no sampled answer answers, one control a question: an answer
    # beside another to the same question, citing another clause, would give it away
    asked = {by_key[k]["id"] for k in taken}
    eligible = sorted(
        k
        for ks in pop.values()
        for k in ks
        if by_key[k]["id"] not in asked and control_ok(by_key[k], gold)
    )
    crng = random.Random(CONTROL_SEED)
    crng.shuffle(eligible)
    chosen: list[str] = []
    for k in eligible:
        if len(chosen) < CONTROLS and by_key[k]["id"] not in {by_key[c]["id"] for c in chosen}:
            chosen.append(k)
    if len(chosen) != CONTROLS:
        raise SystemExit(f"only {len(chosen)} answers can carry a control, not {CONTROLS}")
    controls = []
    for k in chosen:
        a = by_key[k]
        (pasal, ayat), _ = support.citing(a["answer"])[0]
        far = {pasal, *(g.pasal for g in gold[a["id"]])}
        options = sorted(
            (p.number, x.number if ayat is not None else None)
            for p in law.values()
            for x in (p.ayat if ayat is not None else p.ayat[:1])
            if p.number != 1
            and all(abs(p.number - f) >= MIN_GAP for f in far)
            and (ayat is None or x.number is not None)
        )
        controls.append((k, crng.choice(options)))
    items: list[tuple[str, str, tuple[int, int | None] | None]] = [
        *((k, s, None) for s in SAMPLE for k in picked[s]),
        *((k, "control", new) for k, new in controls),
    ]
    rng.shuffle(items)
    return {
        f"a{i:02d}": {"answer": k, "stratum": s, **({"planted": list(new)} if new else {})}
        for i, (k, s, new) in enumerate(items, start=1)
    }


def page_data(
    rows: Sequence[Mapping[str, Any]], drawn: Mapping[str, Mapping[str, Any]]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """(what the page shows, the key). The page: per answer the question, the answer and,
    per cited clause, its brackets, its text from the law (with the corrections) and the
    clauses it refers to. Nothing about any model, flag or verdict."""
    by_key = {key_of(a): a for a in rows}
    asked, law = cs.questions(), cs.load_law()
    answers, key = [], {}
    for pid, d in drawn.items():
        a = by_key[d["answer"]]
        text = a["answer"]
        if "planted" in d:
            new = (d["planted"][0], d["planted"][1])
            text = plant(text, a["citations"][0]["cited_as"], new)
        cites = support.citing(text)
        if "planted" not in d and [generate.cite(*c) for c, _ in cites] != [
            c["cite"] for c in a["citations"]
        ]:
            raise SystemExit(f"{d['answer']}: the citations read now differ from the check's")
        clauses = []
        for n, ((pasal, ayat), brackets) in enumerate(cites, start=1):
            body = support.excerpt(pasal, ayat, law)
            assert body is not None  # every clause of the population exists
            referenced, _ = support_s24s.context((pasal, ayat), [c for c, _ in cites], law)
            clauses.append(
                {
                    "item": f"{pid}-{n}",
                    "label": show(pasal, ayat),
                    "brackets": brackets,
                    "text": body.strip(),
                    "referenced": [[pretty(t), x.strip()] for t, x in referenced],
                }
            )
        answers.append(
            {
                "id": pid,
                "lang": a["lang"],
                "question": asked[a["id"]],
                "answer": text.strip(),
                "clauses": clauses,
            }
        )
        key[pid] = {
            **d,
            "items": [c["item"] for c in clauses],
            "cites": [generate.cite(*c) for c, _ in cites],
        }
    page = {"answers": answers, "header": HEADER, "verdicts": list(VERDICTS)}
    page["page_sha256"] = sha256(answers)
    return page, {
        "seed": SEED,
        "control_seed": CONTROL_SEED,
        "template_sha256": hashlib.sha256(
            TEMPLATE.read_text(encoding="utf-8").encode()
        ).hexdigest(),
        "sample": SAMPLE,
        "population": {s: len(v) for s, v in population(rows).items()},
        "arms_sha256": ARMS_SHA256,
        "page_sha256": page["page_sha256"],
        "answers": key,
    }


def render(page: Mapping[str, Any]) -> str:
    # "<", ">" and "&" escaped so no text can close the <script> it sits in
    blob = json.dumps(page, ensure_ascii=False)
    for ch, esc in (("&", "\\u0026"), ("<", "\\u003c"), (">", "\\u003e")):
        blob = blob.replace(ch, esc)
    html = TEMPLATE.read_text(encoding="utf-8")
    assert html.count(SLOT) == 1
    return html.replace(SLOT, blob)


def build() -> tuple[dict[str, Any], dict[str, Any]]:
    """The page and the key, from the pinned answers; checked against the pinned hashes."""
    rows = arm("shown")
    page, key = page_data(rows, draw(rows))
    if page["page_sha256"] != PAGE_SHA256 or sha256(key) != KEY_SHA256:
        raise SystemExit(
            f"the page ({page['page_sha256']}) or the key ({sha256(key)}) is not the pinned one"
        )
    return page, key


# ---------------------------------------------------------------- the sheet


def read_sheet(path: Path, key: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    """item -> {verdict, note}; raises SheetError with the count and the first 20 problems."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f, strict=True))
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise SheetError(f"{path}: not a readable UTF-8 CSV ({e})") from e
    if not rows or rows[0] != HEADER:
        raise SheetError(f"{path}: the first line must be {','.join(HEADER)}")
    known = [i for d in key["answers"].values() for i in d["items"]]
    problems: list[str] = []
    unmarked: list[str] = []
    sheet: dict[str, dict[str, str]] = {}
    for n, row in enumerate(rows[1:], start=2):
        if not row:
            continue  # a blank line
        if len(row) != len(HEADER):
            problems.append(f"line {n}: {len(row)} fields, not {len(HEADER)}")
            continue
        item, verdict, note, page = row
        if item in sheet:
            problems.append(f"line {n}: {item!r} appears again")
        elif item not in known:
            problems.append(f"line {n}: {item!r} is not an item of this page")
        if verdict == "":
            unmarked.append(item)
        elif verdict not in VERDICTS:
            problems.append(f"line {n}: verdict {verdict!r} is not one of {', '.join(VERDICTS)}")
        if page != key["page_sha256"]:
            problems.append(f"line {n}: page_sha256 {page!r} is not this page's")
        sheet.setdefault(item, {"verdict": verdict, "note": note})
    if unmarked:  # a partial sheet: one problem, not one per line
        problems.insert(0, f"{len(unmarked)} item(s) not marked, e.g. {', '.join(unmarked[:3])}")
    if missing := [i for i in known if i not in sheet]:
        problems.append(f"{len(missing)} item(s) missing, e.g. {', '.join(missing[:3])}")
    if problems:
        raise SheetError(f"{path}: {len(problems)} problem(s): " + "; ".join(problems[:20]))
    return sheet


# ---------------------------------------------------------------- the analysis


def answer_label(marks: Sequence[str]) -> str:
    """An answer is not supported if any of its citations is; unsure if none is and one is
    unsure; supported if every one is."""
    for name in ("not_supported", "unsure"):
        if name in marks:
            return name
    return "supported"


def estimate(rows: Sequence[Mapping[str, Any]], population: Mapping[str, int]) -> dict[str, Any]:
    """Recall, false-alarm rate and precision of `flag` against `label` (supported or
    not_supported; others skipped), each sampled answer weighted by its stratum's
    population over its sample (exact fractions)."""
    drawn = Counter(r["stratum"] for r in rows)
    cells: Counter[tuple[str, bool]] = Counter()
    for r in rows:
        if r["label"] in ("supported", "not_supported"):
            cells[r["label"], r["flag"]] += Fraction(population[r["stratum"]], drawn[r["stratum"]])
    return ratios(cells)


def ratios(cells: Mapping[tuple[str, bool], Fraction | float]) -> dict[str, Any]:
    ns_f, ns_u = cells.get(("not_supported", True), 0), cells.get(("not_supported", False), 0)
    s_f, s_u = cells.get(("supported", True), 0), cells.get(("supported", False), 0)

    def div(a: Any, b: Any) -> Any:
        return a / b if b else None

    return {
        "recall": div(ns_f, ns_f + ns_u),
        "false_alarm": div(s_f, s_f + s_u),
        "precision": div(ns_f, ns_f + s_f),
    }


def intervals(
    rows: Sequence[Mapping[str, Any]],
    population: Mapping[str, int],
    possible: Mapping[str, set[bool]],
    draws: int = DRAWS,
) -> dict[str, list[float] | None]:
    """95% intervals: per stratum, a Dirichlet posterior over its (label, flag) cells with a
    Jeffreys prior (1/2 on each cell the stratum can hold: `possible` flags x the two labels),
    scaled by the stratum's population; 2.5th and 97.5th percentile of each ratio."""
    rng = random.Random(SEED)
    counts = {
        s: Counter((r["label"], r["flag"]) for r in rows if r["stratum"] == s) for s in population
    }
    # an unsure cell only where unsure answers were drawn: they keep their share of the
    # stratum, as in the point estimate, and drop out of the ratios
    cells_of = {
        s: [
            (lab, f)
            for lab in ("not_supported", "supported", "unsure")
            if lab != "unsure" or any(c[0] == "unsure" for c in counts[s])
            for f in sorted(possible[s])
        ]
        for s in population
    }
    out: dict[str, list[float]] = {"recall": [], "false_alarm": [], "precision": []}
    for _ in range(draws):
        cells: Counter[tuple[str, bool]] = Counter()
        for s, n in population.items():
            g = {c: rng.gammavariate(counts[s][c] + 0.5, 1.0) for c in cells_of[s]}
            total = sum(g.values())
            for c, v in g.items():
                cells[c] += n * v / total
        for name, value in ratios(cells).items():
            if value is not None:
                out[name].append(value)
    return {
        name: [v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]] if (v := sorted(vals)) else None
        for name, vals in out.items()
    }


def verdict_name(recall: Any, false_alarm: Any) -> str:
    catches, quiet = recall >= RECALL_BAR, false_alarm <= FALSE_ALARM_BAR
    return {
        (True, True): "fit as a screen",
        (True, False): "catches, but flags too many supported answers",
        (False, True): "misses",
        (False, False): "misses, and flags too many supported answers",
    }[catches, quiet]


def reading(
    rows: Sequence[Mapping[str, Any]],
    population: Mapping[str, int],
    possible: Mapping[str, set[bool]],
) -> dict[str, Any]:
    """The registered reading for one check (prereg section 4)."""
    sides = Counter(r["label"] for r in rows)
    est = estimate(rows, population)
    res: dict[str, Any] = {
        "answers marked": dict(sorted(sides.items())),
        **{k: (None if v is None else round(float(v), 3)) for k, v in est.items()},
    }
    if sides["not_supported"] < MIN_SIDE or sides["supported"] < MIN_SIDE:
        res["reading"] = (
            f"too few to read: {sides['not_supported']} answers marked not supported and "
            f"{sides['supported']} supported (at least {MIN_SIDE} each)"
        )
        return res
    ci = intervals(rows, population, possible)
    name = verdict_name(est["recall"], est["false_alarm"])
    lo_r, hi_r = ci["recall"] or [0, 1]
    lo_f, hi_f = ci["false_alarm"] or [0, 1]
    open_ = []
    if not (lo_r >= RECALL_BAR if est["recall"] >= RECALL_BAR else hi_r < RECALL_BAR):
        open_.append("recall")
    if not (
        hi_f <= FALSE_ALARM_BAR if est["false_alarm"] <= FALSE_ALARM_BAR else lo_f > FALSE_ALARM_BAR
    ):
        open_.append("the false-alarm rate")
    text = name + (
        f" (not settled at this size: the 95% interval for {' and for '.join(open_)} "
        "crosses the bar)"
        if open_
        else ""
    )
    unsure = sides["unsure"]
    if unsure:
        other = []
        for as_ in ("not_supported", "supported"):
            moved = [{**r, "label": as_ if r["label"] == "unsure" else r["label"]} for r in rows]
            e = estimate(moved, population)
            other.append(verdict_name(e["recall"], e["false_alarm"]))
        res["unsure counted as not supported / as supported"] = other
        if any(o != name for o in other):
            text += f"; depends on the {unsure} unsure answer(s)"
    # compared above unrounded; rounded only for the record
    shown = {k: None if v is None else [round(x, 3) for x in v] for k, v in ci.items()}
    return res | {"ci95": shown, "reading": text}


def kappa(pairs: Sequence[tuple[str, str]]) -> float | None:
    """Cohen's kappa on (check, person) pairs, two categories."""
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    cats = {x for p in pairs for x in p}
    pe = sum(
        (sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n) for c in cats
    )
    return round((po - pe) / (1 - pe), 3) if pe < 1 else None


def summarise(
    sheet: Mapping[str, Mapping[str, str]],
    key: Mapping[str, Any],
    arms: Mapping[str, Sequence[Mapping[str, Any]]],
) -> dict[str, Any]:
    entries = key["answers"]
    pop = {s: key["population"][s] for s in SAMPLE}
    controls = {pid: d for pid, d in entries.items() if d["stratum"] == "control"}
    caught = sum(sheet[d["items"][0]]["verdict"] == "not_supported" for d in controls.values())
    res: dict[str, Any] = {
        "page_sha256": key["page_sha256"],
        "seed": SEED,
        "population": pop,
        "sample": SAMPLE,
        "bars": {"recall": str(RECALL_BAR), "false alarms": str(FALSE_ALARM_BAR)},
        "controls": {
            "caught": caught,
            "of": len(controls),
            "needed": CONTROL_PASS,
            "marks": {pid: sheet[d["items"][0]] for pid, d in sorted(controls.items())},
        },
        "citation marks": dict(
            sorted(
                Counter(
                    sheet[i]["verdict"]
                    for d in entries.values()
                    if d["stratum"] != "control"
                    for i in d["items"]
                ).items()
            )
        ),
    }
    if caught < CONTROL_PASS:
        res["reading"] = (
            f"invalid check: {caught} of {len(controls)} planted citations marked not "
            f"supported, fewer than {CONTROL_PASS}; nothing is read"
        )
        return res
    by_key = {name: {key_of(a): a for a in rows} for name, rows in arms.items()}
    real = {pid: d for pid, d in entries.items() if d["stratum"] != "control"}
    labels = {
        pid: answer_label([sheet[i]["verdict"] for i in d["items"]]) for pid, d in real.items()
    }
    out: dict[str, Any] = {}
    for name in ARMS:
        rows = [
            {
                "stratum": d["stratum"],
                "label": labels[pid],
                "flag": by_key[name][d["answer"]]["flag"] == "not_supported",
            }
            for pid, d in real.items()
        ]
        strata = population(arms["shown"])
        possible = {
            s: {by_key[name][k]["flag"] == "not_supported" for k in strata[s]} for s in SAMPLE
        }
        r = reading(rows, pop, possible)
        flagged = [x for x in rows if x["flag"] and x["label"] in ("supported", "not_supported")]
        k = sum(x["label"] == "not_supported" for x in flagged)
        r["flagged in the sample, marked not supported"] = f"{k} of {len(flagged)}"
        pairs = [
            (c["verdict"], sheet[i]["verdict"])
            for pid, d in real.items()
            for i, c in zip(d["items"], by_key[name][d["answer"]]["citations"], strict=True)
        ]
        r["per citation (check, person)"] = {
            f"{a}, {b}": n for (a, b), n in sorted(Counter(pairs).items())
        }
        r["per citation kappa (supported / not supported, both sides)"] = kappa(
            [p for p in pairs if p[0] != "unclear" and p[1] != "unsure"]
        )
        out[name] = r
    res["primary: more shown (S24s)"] = out["shown"]
    res["reading"] = out["shown"]["reading"]
    res["secondary: S24o's check on the same answers"] = out["original"]
    shown = by_key["shown"]
    res["descriptive"] = {
        "answer labels by stratum": {
            s: dict(
                sorted(Counter(labels[p] for p, d in real.items() if d["stratum"] == s).items())
            )
            for s in SAMPLE
        },
        "code-made catch set (no gold article) in the sample, by label": dict(
            sorted(
                Counter(labels[p] for p, d in real.items() if shown[d["answer"]]["catch"]).items()
            )
        ),
        "fully correct in the sample, by label and flag": {
            f"{lab}, {'flagged' if fl else 'not flagged'}": n
            for (lab, fl), n in sorted(
                Counter(
                    (labels[p], shown[d["answer"]]["flag"] == "not_supported")
                    for p, d in real.items()
                    if shown[d["answer"]]["fully_correct"]
                ).items()
            )
        },
        "Claude's post hoc reading against the person": {
            p: {"answer": d["answer"], "claude": POST_HOC[d["answer"]], "person": labels[p]}
            for p, d in sorted(real.items())
            if d["answer"] in POST_HOC
        },
        "notes": {
            i: sheet[i]["note"]
            for d in entries.values()
            for i in d["items"]
            if sheet[i]["note"].strip()
        },
    }
    read = res["descriptive"]["Claude's post hoc reading against the person"].values()
    scored = [r for r in read if r["claude"] in EXPECTED and r["person"] != "unsure"]
    res["descriptive"][
        "post hoc agreement (real error/miss = not supported, false alarm = supported)"
    ] = f"{sum(EXPECTED[r['claude']] == r['person'] for r in scored)} of {len(scored)}"
    return res


# ---------------------------------------------------------------- power, before any sheet


def power(sims: int = 2000) -> dict[str, Any]:
    """The chance of each verdict for the primary (point estimates, no unsure answers) when a
    person would call a share pf of the flagged answers and pu of the others not supported,
    in every stratum alike; each stratum's flags as in the population."""
    rows = arm("shown")
    pop = population(rows)
    flagged = {key_of(a) for a in rows if a["flag"] == "not_supported"}
    size = {s: len(ks) for s, ks in pop.items()}
    share = {s: Fraction(len(set(ks) & flagged), len(ks)) for s, ks in pop.items()}
    total_f = sum(size[s] * share[s] for s in pop)
    rng = random.Random(SEED)
    grid: dict[str, Any] = {}
    for pf in (0.6, 0.75, 0.9, 0.95):
        for pu in (0.03, 0.1, 0.2):
            total_u = sum(size.values()) - total_f
            true_r = total_f * pf / (total_f * pf + total_u * pu)
            true_fa = total_f * (1 - pf) / (total_f * (1 - pf) + total_u * (1 - pu))
            seen: Counter[str] = Counter()
            for _ in range(sims):
                sample = []
                for s, n in SAMPLE.items():
                    for _ in range(n):
                        flag = rng.random() < share[s]
                        bad = rng.random() < (pf if flag else pu)
                        label = "not_supported" if bad else "supported"
                        sample.append({"stratum": s, "flag": flag, "label": label})
                sides = Counter(r["label"] for r in sample)
                if min(sides["not_supported"], sides["supported"]) < MIN_SIDE:
                    seen["too few to read"] += 1
                    continue
                e = estimate(sample, size)
                seen[verdict_name(e["recall"], e["false_alarm"])] += 1
            key = f"pf {pf}, pu {pu} (true recall {true_r:.2f}, false alarms {true_fa:.2f})"
            grid[key] = {k: round(v / sims, 3) for k, v in sorted(seen.items())}
            print(key, grid[key], flush=True)
    return grid


# ---------------------------------------------------------------- git checks (S6ag's)


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False)


def locked_commit(path: Path = SHEET_COPY) -> str:
    """The commit that added the locked sheet, if git shows it added once (full history),
    alone in that commit, unchanged since (index and working tree) and pushed."""
    p = path.as_posix()
    if git("rev-parse", "--is-shallow-repository").stdout.strip() != "false":
        raise SystemExit("a shallow clone (or no git): earlier commits of the sheet can't be seen")
    if git("rev-parse", "--verify", "--quiet", "origin/main").returncode:
        raise SystemExit("no origin/main: fetch it first")
    if (
        git("ls-files", "--error-unmatch", p).returncode
        or not git("log", "--format=%H", "--", p).stdout
    ):
        raise SystemExit(f"{p} is not committed: commit and push it first")
    if (
        git("diff", "--quiet", "HEAD", "--", p).returncode
        or git("diff", "--quiet", "--cached", "HEAD", "--", p).returncode
    ):
        raise SystemExit(f"{p} differs from its committed version")
    refs = ("--branches", "--remotes", "--tags", "--full-history", "--no-merges", "--", p)
    touched = git("rev-list", *refs).stdout.split()
    if len(touched) != 1:
        raise SystemExit(f"{p} was committed {len(touched)} times: the first sheet is the one")
    if git("diff", "--quiet", touched[0], "HEAD", "--", p).returncode:
        raise SystemExit(f"{p} changed after its commit (in a merge)")
    files = git("diff-tree", "--no-commit-id", "--name-only", "-r", touched[0]).stdout.split()
    if files != [p]:
        raise SystemExit(f"the sheet's commit also changes {files}: commit the sheet alone")
    if git("merge-base", "--is-ancestor", touched[0], "origin/main").returncode:
        raise SystemExit(f"{p} is committed but not pushed: push it first")
    return touched[0]


CODE = [
    "scripts/flag_labels.py",
    "scripts/flag_labels.html",
    "scripts/citation_support.py",
    "src/pdp_rag_eval",
    "data/uu-27-2022.txt",
    "data/golden",
    KEY.as_posix(),
    *ARMS.values(),
    "pyproject.toml",
    "uv.lock",
]


def code_unchanged(since: str) -> None:
    """The analysis code and its inputs are as they were when the prereg was first committed
    (the registration), at the sheet's commit, in HEAD and on disk."""
    added = git("log", "--diff-filter=A", "--format=%H", "--", PREREG).stdout.split()
    if not added:
        raise SystemExit(f"{PREREG} is not committed: nothing is registered")
    registered = added[-1]  # the first commit that added it
    if git("merge-base", "--is-ancestor", registered, since).returncode:
        raise SystemExit("the prereg was first committed after the sheet: not registered")
    if git("diff", "--quiet", registered, since, "--", *CODE).returncode:
        raise SystemExit(
            f"the analysis code changed between the registration ({registered[:12]}) and the "
            "sheet's commit: not run"
        )
    for args in (("diff", "--quiet", since, "HEAD", "--"), ("diff", "--quiet", "HEAD", "--")):
        if git(*args, *CODE).returncode:
            raise SystemExit(
                "the analysis code changed after the sheet was committed: not run (to run the "
                f"registered code, check out {since} in a separate worktree and run it there)"
            )


def load_key() -> dict[str, Any]:
    key: dict[str, Any] = json.loads(KEY.read_text(encoding="utf-8"))
    if sha256(key) != KEY_SHA256:
        raise SystemExit(f"{KEY.as_posix()} is not the pinned key")
    return key


def cmd_page(out: Path) -> None:
    page, key = build()
    text = json.dumps(key, indent=1, ensure_ascii=False) + "\n"
    if KEY.exists() and KEY.read_text(encoding="utf-8") != text:
        raise SystemExit(f"{KEY.as_posix()} exists and differs from the key drawn now")
    KEY.parent.mkdir(parents=True, exist_ok=True)
    KEY.write_text(text, encoding="utf-8", newline="\n")
    out.write_text(render(page), encoding="utf-8", newline="\n")
    n = sum(len(a["clauses"]) for a in page["answers"])
    print(f"{out}: {len(page['answers'])} answers, {n} cited clauses, page {PAGE_SHA256[:12]}")


def cmd_lock(sheet_path: Path) -> None:
    read_sheet(sheet_path, load_key())  # refuses before anything is written
    if SHEET_COPY.exists():
        raise SystemExit(f"{SHEET_COPY.as_posix()} exists: the first complete sheet is the one")
    SHEET_COPY.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(sheet_path, SHEET_COPY)
    print(f"locked as {SHEET_COPY.as_posix()}: commit and push it alone, then run `analyse`")


def cmd_analyse(out: Path = RESULT) -> None:
    commit = locked_commit()
    code_unchanged(commit)
    key = load_key()
    sheet = read_sheet(SHEET_COPY, key)
    if out.exists() or git("log", "--all", "--format=%H", "--", out.as_posix()).stdout.strip():
        raise SystemExit(f"{out.as_posix()} exists or was committed: the analysis runs once")
    _, built = build()  # the page and key drawn now are the pinned ones
    if built != key:
        raise SystemExit("the key drawn now differs from the committed key")
    res = summarise(sheet, key, {name: arm(name) for name in ARMS})
    res["sheet"] = {
        "path": SHEET_COPY.as_posix(),
        "sha256": hashlib.sha256(SHEET_COPY.read_bytes()).hexdigest(),
        "commit": commit,
    }
    res["git_head"] = git("rev-parse", "HEAD").stdout.strip()
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")
    print(res["reading"])


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("power")
    pg = sub.add_parser("page")
    pg.add_argument("--out", type=Path, required=True)
    lk = sub.add_parser("lock")
    lk.add_argument("sheet", type=Path, help="the CSV downloaded from the page")
    sub.add_parser("analyse")  # always to RESULT
    args = ap.parse_args(argv)
    for name in ("sheet", "out"):
        if getattr(args, name, None) is not None:
            setattr(args, name, getattr(args, name).resolve())  # given from anywhere
    os.chdir(ROOT)  # every other path is the repository's
    try:
        if args.command == "power":
            power()
        elif args.command == "page":
            cmd_page(args.out)
        elif args.command == "lock":
            cmd_lock(args.sheet)
        else:
            cmd_analyse()
    except SheetError as e:
        raise SystemExit(f"refused: {e}") from None
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
