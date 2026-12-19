"""S24u: the page for a person to label the citation check's flags, and the registered
analysis of the labels (scripts/flag_labels.py). Synthetic sheets only; no model runs."""

from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("flag_labels", SCRIPTS / "flag_labels.py")
assert spec is not None
assert spec.loader is not None
fl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fl)

PAGE, KEY = fl.build()
ENTRIES = KEY["answers"]
CONTROLS = {pid: d for pid, d in ENTRIES.items() if d["stratum"] == "control"}
ITEMS = [i for d in ENTRIES.values() for i in d["items"]]
SHOWN = {fl.key_of(a): a for a in fl.arm("shown")}
TO_SHEET = {"supported": "supported", "not_supported": "not_supported", "unclear": "unsure"}


def agree(pid: str, item: str) -> str:
    """What the primary check said about this citation, as a person's mark."""
    d = ENTRIES[pid]
    if d["stratum"] == "control":
        return "not_supported"
    return TO_SHEET[SHOWN[d["answer"]]["citations"][d["items"].index(item)]["verdict"]]


def rows(
    marks: dict[str, str] | None = None, notes: dict[str, str] | None = None
) -> list[list[str]]:
    """A complete sheet that agrees with the primary check, except `marks`."""
    marks, notes = marks or {}, notes or {}
    return [fl.HEADER] + [
        [i, marks.get(i, agree(pid, i)), notes.get(i, ""), KEY["page_sha256"]]
        for pid, d in ENTRIES.items()
        for i in d["items"]
    ]


def write(path: Path, data: list[list[str]], bom: bool = True) -> Path:
    with path.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        csv.writer(f, lineterminator="\r\n").writerows(data)
    return path


def sheet_of(data: list[list[str]]) -> dict[str, dict[str, str]]:
    return {r[0]: {"verdict": r[1], "note": r[2]} for r in data[1:]}


def arms() -> dict[str, list[dict[str, Any]]]:
    return {name: fl.arm(name) for name in fl.ARMS}


# ---------------------------------------------------------------- the sample and the page


def test_sample_and_key_are_the_pinned_ones() -> None:
    assert {s: len(v) for s, v in fl.population(fl.arm("shown")).items()} == {
        "post hoc": 40,
        "flagged": 93,
        "not flagged": 162,
    }
    assert KEY["population"] == {"post hoc": 40, "flagged": 93, "not flagged": 162}
    assert len(ENTRIES) == 66
    assert len(CONTROLS) == 6
    assert len(ITEMS) == 110
    counts = {s: sum(d["stratum"] == s for d in ENTRIES.values()) for s in fl.SAMPLE}
    assert counts == fl.SAMPLE
    # the committed key is what the code draws now
    assert json.loads((ROOT / fl.KEY).read_text("utf-8")) == KEY
    assert fl.sha256(KEY) == fl.KEY_SHA256
    assert PAGE["page_sha256"] == fl.PAGE_SHA256


def test_post_hoc_readings_name_real_answers() -> None:
    assert len(fl.POST_HOC) == 40
    assert set(fl.POST_HOC) <= set(SHOWN)
    flagged = [k for k in fl.POST_HOC if SHOWN[k]["flag"] == "not_supported"]
    # README: 32 flags on fully correct answers (16 / 11 / 5) and one S24o-only miss caught
    readings = [fl.POST_HOC[k] for k in flagged if SHOWN[k]["fully_correct"]]
    assert {r: readings.count(r) for r in set(readings)} == {
        "real error": 16,
        "false alarm": 11,
        "borderline": 5,
    }


def test_controls_are_planted_on_answers_outside_the_sample() -> None:
    sampled = {d["answer"] for d in ENTRIES.values() if d["stratum"] != "control"}
    by_id = {a["id"]: a for a in PAGE["answers"]}
    for pid, d in CONTROLS.items():
        assert d["answer"] not in sampled
        original = SHOWN[d["answer"]]
        assert len(original["citations"]) == 1
        assert len(d["items"]) == 1
        pasal, ayat = d["planted"]
        assert d["cites"] == [f"Pasal {pasal}" + (f" ayat {ayat}" if ayat else "")]
        assert d["cites"] != [original["citations"][0]["cite"]]
        page = by_id[pid]
        assert page["clauses"][0]["label"] == fl.show(pasal, ayat)
        # only the brackets changed
        assert page["answer"] != original["answer"].strip()
        assert (
            fl.plant(
                original["answer"], original["citations"][0]["cited_as"], (pasal, ayat)
            ).strip()
            == page["answer"]
        )


def test_plant_and_control_ok() -> None:
    assert fl.plant(
        "x [Pasal 5 ayat (2)] y [Pasal 5 ayat (2)]", ["[Pasal 5 ayat (2)]"], (40, 1)
    ) == ("x [Pasal 40 ayat (1)] y [Pasal 40 ayat (1)]")
    assert fl.plant("[Pasal 5 ayat 2] y", ["[Pasal 5 ayat 2]"], (40, 3)) == "[Pasal 40 ayat 3] y"
    assert fl.plant("a [Pasal 5].", ["[Pasal 5]"], (60, None)) == "a [Pasal 60]."
    gold = {"q": ()}
    one = {"id": "q", "answer": "a [Pasal 5]", "citations": [{"cited_as": ["[Pasal 5]"]}]}
    assert fl.control_ok(one, gold)
    assert not fl.control_ok(one | {"id": "unanswerable"}, gold)
    assert not fl.control_ok(one | {"answer": "Pasal 5 says a [Pasal 5]"}, gold)
    assert not fl.control_ok(one | {"citations": [{"cited_as": ["[Pasal 5 huruf a]"]}]}, gold)
    assert not fl.control_ok(one | {"citations": [{}, {}]}, gold)


def test_page_shows_the_texts_and_nothing_about_models_or_flags() -> None:
    html = fl.render(PAGE)
    assert "Content-Security-Policy" in html
    assert "default-src 'none'" in html
    lower = html.lower()
    for word in (
        "mistral",
        "aya-expanse",
        "granite",
        "phi4",
        "qwen",
        "llama",
        "gemma",
        "sailor",
        "stratum",
        "not flagged",
        "post hoc",
        "new-answers-s24s/",
        "citation-support-s24s/",
        'not_supported": ',
        '"flag"',
        '"planted"',
        '"catch"',
    ):
        assert word not in lower, word
    for a in PAGE["answers"]:
        assert set(a) == {"id", "lang", "question", "answer", "clauses"}
        for c in a["clauses"]:
            assert set(c) == {"item", "label", "brackets", "text", "referenced"}
            assert c["text"]
            assert all(b in a["answer"] for b in c["brackets"])
    # every sampled answer's page text is the saved answer, untouched
    for a in PAGE["answers"]:
        d = ENTRIES[a["id"]]
        if d["stratum"] != "control":
            assert a["answer"] == SHOWN[d["answer"]]["answer"].strip()


def test_page_json_cannot_close_its_script() -> None:
    page = {**PAGE, "answers": [{**PAGE["answers"][0], "question": "</script><b>&"}]}
    html = fl.render(page)
    blob = html.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0]
    assert "<" not in blob
    assert ">" not in blob
    assert "&" not in blob
    assert json.loads(blob)["answers"][0]["question"] == "</script><b>&"


def test_changed_answers_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(fl.ARMS_SHA256, "original", "0" * 64)
    with pytest.raises(SystemExit, match="not the pinned"):
        fl.arm("original")
    monkeypatch.undo()
    monkeypatch.setattr(fl, "PAGE_SHA256", "0" * 64)
    with pytest.raises(SystemExit, match="not the pinned one"):
        fl.build()


# ---------------------------------------------------------------- the sheet


def test_valid_sheet_read(tmp_path: Path) -> None:
    note = 'a note, with "quotes"'
    for bom in (True, False):
        data = rows(notes={ITEMS[0]: note})
        sheet = fl.read_sheet(write(tmp_path / f"s{bom}.csv", data, bom), KEY)
        assert len(sheet) == 110
        assert sheet[ITEMS[0]]["note"] == note


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda r: r[:-1], "1 item\\(s\\) missing"),
        (lambda r: [*r, r[1]], "appears again"),
        (lambda r: [*r, ["a99-1", "supported", "", KEY["page_sha256"]]], "not an item"),
        (lambda r: [r[0], [r[1][0], "", "", r[1][3]], *r[2:]], "1 item\\(s\\) not marked"),
        (lambda r: [r[0], [r[1][0], "Supported", "", r[1][3]], *r[2:]], "verdict 'Supported'"),
        (lambda r: [r[0], [r[1][0], "supported ", "", r[1][3]], *r[2:]], "verdict 'supported '"),
        (lambda r: [r[0], [*r[1][:3], "0" * 64], *r[2:]], "is not this page's"),
        (lambda r: [r[0], r[1][:3], *r[2:]], "3 fields"),
        (lambda r: [["item_id", "verdict", "note"], *r[1:]], "first line"),
    ],
)
def test_sheet_refused(tmp_path: Path, change: Any, message: str) -> None:
    with pytest.raises(fl.SheetError, match=message):
        fl.read_sheet(write(tmp_path / "x.csv", change(rows())), KEY)


def test_sheet_refused_whole_file(tmp_path: Path) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_bytes(b"item_id,verdict\xff")
    with pytest.raises(fl.SheetError, match="not a readable"):
        fl.read_sheet(bad, KEY)
    bad.write_text('item_id,verdict,note,page_sha256\r\na01-1,"supported\r\n', "utf-8")
    with pytest.raises(fl.SheetError):
        fl.read_sheet(bad, KEY)
    bad.write_text("", "utf-8")
    with pytest.raises(fl.SheetError, match="first line"):
        fl.read_sheet(bad, KEY)


def test_sheet_kept_byte_for_byte() -> None:
    # read the rule, not `git check-attr`: verify_staged.sh runs the tests outside a git tree
    rules = (ROOT / ".gitattributes").read_text("utf-8").splitlines()
    assert f"{fl.SHEET_COPY.as_posix()} -text" in rules
    hooks = (ROOT / ".pre-commit-config.yaml").read_text("utf-8")
    assert hooks.count("flag-labels-s24u/sheet") == 3  # whitespace, end of file, line endings


# ---------------------------------------------------------------- the analysis


def test_answer_label() -> None:
    assert fl.answer_label(["supported", "not_supported", "unsure"]) == "not_supported"
    assert fl.answer_label(["supported", "unsure"]) == "unsure"
    assert fl.answer_label(["supported"]) == "supported"


def r(stratum: str, label: str, flag: bool) -> dict[str, Any]:
    return {"stratum": stratum, "label": label, "flag": flag}


def test_estimate_weights_each_stratum() -> None:
    # stratum A: 10 in the population, 2 drawn; B: 30, 3 drawn
    sample = [
        r("A", "not_supported", True),
        r("A", "supported", True),
        r("B", "not_supported", False),
        r("B", "supported", False),
        r("B", "unsure", False),  # drawn, so it counts in B's weight, but has no label side
    ]
    e = fl.estimate(sample, {"A": 10, "B": 30})
    # weights 5 and 10: NS flagged 5, NS not 10, S flagged 5, S not 10
    assert e == {
        "recall": Fraction(1, 3),
        "false_alarm": Fraction(1, 3),
        "precision": Fraction(1, 2),
    }
    assert fl.estimate([r("A", "supported", False)], {"A": 3})["recall"] is None


def test_verdict_boundaries() -> None:
    assert fl.verdict_name(Fraction(11, 15), Fraction(1, 10)) == "fit as a screen"
    assert fl.verdict_name(Fraction(11, 15) - Fraction(1, 10**6), Fraction(1, 10)) == "misses"
    assert (
        fl.verdict_name(Fraction(1), Fraction(1, 10) + Fraction(1, 10**6))
        == "catches, but flags too many supported answers"
    )
    assert fl.verdict_name(0, 1) == "misses, and flags too many supported answers"


POSSIBLE = {"A": {True}, "B": {False}}


def test_reading_too_few_and_settled() -> None:
    few = [r("A", "not_supported", True)] * 7 + [r("B", "supported", False)] * 30
    assert fl.reading(few, {"A": 10, "B": 30}, POSSIBLE)["reading"].startswith("too few to read")
    clean = [r("A", "not_supported", True)] * 20 + [r("B", "supported", False)] * 30
    res = fl.reading(clean, {"A": 40, "B": 60}, POSSIBLE)
    assert res["reading"] == "fit as a screen"  # nothing missed or wrongly flagged: settled
    assert res["recall"] == 1.0
    assert res["ci95"]["recall"][0] >= 11 / 15


def test_reading_unsettled_and_unsure() -> None:
    # recall 0.8 (bar 0.733) on few answers: catches, interval crosses the bar
    sample = (
        [r("A", "not_supported", True)] * 8
        + [r("A", "supported", True)] * 2
        + [r("B", "not_supported", False)] * 2
        + [r("B", "supported", False)] * 18
    )
    res = fl.reading(sample, {"A": 10, "B": 20}, {"A": {True}, "B": {False}})
    assert res["recall"] == 0.8
    assert res["false_alarm"] == 0.1
    assert res["reading"].startswith("fit as a screen (not settled at this size")
    assert "recall and for the false-alarm rate" in res["reading"]
    lo, hi = res["ci95"]["recall"]
    assert lo < 0.8 < hi
    # two unsure answers in B that would be misses if counted as not supported
    unsure = [*sample, r("B", "unsure", False), r("B", "unsure", False)]
    res = fl.reading(unsure, {"A": 10, "B": 22}, {"A": {True}, "B": {False}})
    assert res["unsure counted as not supported / as supported"][0] == "misses"
    assert res["reading"].endswith("; depends on the 2 unsure answer(s)")


def test_intervals_with_an_empty_cell() -> None:
    sample = [r("A", "not_supported", True)] * 10 + [r("B", "supported", False)] * 10
    # no miss and no false alarm seen, but the prior keeps both possible: no degenerate interval
    ci = fl.intervals(sample, {"A": 10, "B": 10}, POSSIBLE, draws=2000)
    assert ci["recall"] is not None
    assert ci["false_alarm"] is not None
    assert 0.5 < ci["recall"][0] < ci["recall"][1] <= 1.0
    assert 0.0 <= ci["false_alarm"][0] < ci["false_alarm"][1] < 0.5
    assert ci == fl.intervals(sample, {"A": 10, "B": 10}, POSSIBLE, draws=2000)  # seeded


def test_kappa() -> None:
    assert fl.kappa([("a", "a"), ("b", "b")]) == 1.0
    assert fl.kappa([]) is None
    assert fl.kappa([("a", "a")] * 3) is None  # one category: undefined
    pairs = [("a", "a")] * 20 + [("a", "b")] * 5 + [("b", "a")] * 10 + [("b", "b")] * 15
    assert fl.kappa(pairs) == 0.4


def test_summarise_agreeing_sheet() -> None:
    res = fl.summarise(sheet_of(rows()), KEY, arms())
    assert res["controls"]["caught"] == 6
    primary = res["primary: more shown (S24s)"]
    # a person who marks exactly what the check said: no miss, no false alarm
    assert primary["recall"] == 1.0
    assert primary["false_alarm"] == 0.0
    assert res["reading"].startswith("fit as a screen")
    assert primary["per citation kappa (supported / not supported, both sides)"] == 1.0
    assert sum(primary["per citation (check, person)"].values()) == 104
    assert "secondary: S24o's check on the same answers" in res
    post = res["descriptive"]["Claude's post hoc reading against the person"]
    assert len(post) == 12
    assert all(v["answer"] in fl.POST_HOC for v in post.values())


def test_summarise_missed_controls_invalidate() -> None:
    first = [d["items"][0] for d in CONTROLS.values()]
    res = fl.summarise(sheet_of(rows(dict.fromkeys(first[:2], "unsure"))), KEY, arms())
    assert res["reading"].startswith("invalid check: 4 of 6")
    assert "primary: more shown (S24s)" not in res
    assert sum(res["citation marks"].values()) == 104  # recorded even when invalid
    one = fl.summarise(sheet_of(rows({first[0]: "supported"})), KEY, arms())
    assert "primary: more shown (S24s)" in one


def test_power_runs() -> None:
    grid = fl.power(sims=20)
    assert len(grid) == 12
    assert all(abs(sum(v.values()) - 1) < 1e-9 for v in grid.values())


# ---------------------------------------------------------------- lock, analyse, git


def test_lock_then_analyse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy, out = tmp_path / "copy" / "sheet.csv", tmp_path / "res.json"
    monkeypatch.setattr(fl, "SHEET_COPY", copy)
    monkeypatch.setattr(fl, "KEY", ROOT / fl.KEY)
    with pytest.raises(fl.SheetError):  # a partial sheet is refused before anything is written
        fl.cmd_lock(write(tmp_path / "bad.csv", rows()[:-1]))
    assert not copy.exists()
    sheet = write(tmp_path / "sheet.csv", rows())
    fl.cmd_lock(sheet)
    assert copy.read_bytes() == sheet.read_bytes()
    with pytest.raises(SystemExit, match="first complete sheet"):
        fl.cmd_lock(sheet)
    monkeypatch.setattr(fl, "locked_commit", lambda: "c0ffee")
    monkeypatch.setattr(fl, "PREREG", "no-such-prereg.md")
    with pytest.raises(SystemExit, match="nothing is registered"):
        fl.cmd_analyse(out)
    monkeypatch.setattr(fl, "code_unchanged", lambda since: None)
    fl.cmd_analyse(out)
    res = json.loads(out.read_text("utf-8"))
    assert res["sheet"]["commit"] == "c0ffee"
    assert res["reading"].startswith("fit as a screen")
    with pytest.raises(SystemExit, match="runs once"):
        fl.cmd_analyse(out)


def test_analyse_refuses_a_changed_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    key = tmp_path / "key.json"
    key.write_text(json.dumps({**KEY, "seed": 1}), "utf-8")
    monkeypatch.setattr(fl, "KEY", key)
    with pytest.raises(SystemExit, match="not the pinned key"):
        fl.load_key()


def run(cwd: Path, *args: str) -> None:
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


def repo_with_origin(tmp_path: Path) -> Path:
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    run(tmp_path, "git", "init", "-q", "--bare", "-b", "main", str(remote))
    run(tmp_path, "git", "init", "-q", "-b", "main", str(repo))
    for k, v in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")):
        run(repo, "git", "config", k, v)
    run(repo, "git", "remote", "add", "origin", str(remote))
    return repo


def test_locked_commit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = repo_with_origin(tmp_path)
    monkeypatch.chdir(repo)
    sheet = Path("sheet.csv")
    with pytest.raises(SystemExit, match="no origin/main"):
        fl.locked_commit(sheet)
    run(repo, "git", "commit", "-q", "--allow-empty", "-m", "start")
    run(repo, "git", "push", "-q", "origin", "main")
    sheet.write_text("a\n", "utf-8")
    with pytest.raises(SystemExit, match="not committed"):
        fl.locked_commit(sheet)
    run(repo, "git", "add", "sheet.csv")
    with pytest.raises(SystemExit, match="not committed"):  # staged only
        fl.locked_commit(sheet)
    run(repo, "git", "commit", "-q", "-m", "sheet")
    with pytest.raises(SystemExit, match="not pushed"):
        fl.locked_commit(sheet)
    run(repo, "git", "push", "-q", "origin", "main")
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    assert fl.locked_commit(sheet) == head.strip()
    sheet.write_text("b\n", "utf-8")
    with pytest.raises(SystemExit, match="differs from its committed"):
        fl.locked_commit(sheet)
    run(repo, "git", "commit", "-q", "-am", "changed")
    with pytest.raises(SystemExit, match="committed 2 times"):
        fl.locked_commit(sheet)
    run(repo, "git", "push", "-q", "origin", "main")
    shallow = tmp_path / "shallow"
    run(
        tmp_path,
        "git",
        "clone",
        "-q",
        "--depth",
        "1",
        (tmp_path / "remote.git").as_uri(),
        str(shallow),
    )
    monkeypatch.chdir(shallow)
    with pytest.raises(SystemExit, match="shallow"):
        fl.locked_commit(sheet)


def test_sheet_commit_must_be_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = repo_with_origin(tmp_path)
    monkeypatch.chdir(repo)
    run(repo, "git", "commit", "-q", "--allow-empty", "-m", "start")
    Path("sheet.csv").write_text("a\n", "utf-8")
    Path("code.py").write_text("x = 1\n", "utf-8")
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-q", "-m", "sheet and code")
    run(repo, "git", "push", "-q", "origin", "main")
    with pytest.raises(SystemExit, match=r"also changes \['code.py', 'sheet.csv'\]"):
        fl.locked_commit(Path("sheet.csv"))


def test_analysis_code_frozen_at_the_sheets_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = repo_with_origin(tmp_path)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(fl, "CODE", ["code.py"])
    monkeypatch.setattr(fl, "PREREG", "prereg.md")
    Path("code.py").write_text("x = 1\n", "utf-8")
    run(repo, "git", "add", "code.py")
    run(repo, "git", "commit", "-q", "-m", "code")
    with pytest.raises(SystemExit, match="nothing is registered"):
        fl.code_unchanged("HEAD")
    Path("prereg.md").write_text("rule\n", "utf-8")
    run(repo, "git", "add", "prereg.md")
    run(repo, "git", "commit", "-q", "-m", "prereg")
    Path("sheet.csv").write_text("a\n", "utf-8")
    run(repo, "git", "add", "sheet.csv")
    run(repo, "git", "commit", "-q", "-m", "sheet")
    since = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    fl.code_unchanged(since.strip())
    Path("code.py").write_text("x = 2\n", "utf-8")
    with pytest.raises(SystemExit, match="code changed"):  # on disk
        fl.code_unchanged(since.strip())
    run(repo, "git", "commit", "-q", "-am", "later")
    with pytest.raises(SystemExit, match="code changed"):  # committed after the sheet
        fl.code_unchanged(since.strip())


def test_code_list_names_real_paths() -> None:
    for path in fl.CODE:
        assert (ROOT / path).exists(), path


def test_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)  # main() changes directory; this puts it back afterwards
    with pytest.raises(SystemExit):
        fl.main(["lock"])  # the sheet is required
    out = tmp_path / "page.html"
    monkeypatch.setattr(fl, "KEY", tmp_path / "key.json")
    assert fl.main(["page", "--out", str(out)]) == 0
    assert (tmp_path / "key.json").read_text("utf-8") == (
        ROOT / "docs/results/flag-labels-s24u/key.json"
    ).read_text("utf-8")
    assert out.read_text("utf-8") == fl.render(PAGE)
    (tmp_path / "key.json").write_text("{}", "utf-8")
    with pytest.raises(SystemExit, match="differs from the key drawn now"):
        fl.main(["page", "--out", str(out)])
    bad = write(tmp_path / "bad.csv", rows()[:-1])
    monkeypatch.setattr(fl, "KEY", ROOT / "docs/results/flag-labels-s24u/key.json")
    with pytest.raises(SystemExit, match="refused: "):
        fl.main(["lock", str(bad)])


def test_code_frozen_from_the_registration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A change between the prereg's first commit and the sheet's commit is refused, even when
    the code is unchanged from the sheet on; a later edit of the prereg doesn't move the anchor."""
    repo = repo_with_origin(tmp_path)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(fl, "CODE", ["code.py"])
    monkeypatch.setattr(fl, "PREREG", "prereg.md")
    Path("code.py").write_text("x = 1\n", "utf-8")
    Path("prereg.md").write_text("rule\n", "utf-8")
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-q", "-m", "registered")
    Path("code.py").write_text("x = 2\n", "utf-8")
    Path("prereg.md").write_text("rule, edited\n", "utf-8")
    run(repo, "git", "commit", "-q", "-am", "the rule moved after registration")
    Path("sheet.csv").write_text("a\n", "utf-8")
    run(repo, "git", "add", "sheet.csv")
    run(repo, "git", "commit", "-q", "-m", "sheet")
    since = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    with pytest.raises(SystemExit, match="between the registration"):
        fl.code_unchanged(since.strip())


def test_controls_answer_their_own_questions() -> None:
    by_q = [SHOWN[d["answer"]]["id"] for d in ENTRIES.values()]
    controls = [SHOWN[d["answer"]]["id"] for d in CONTROLS.values()]
    assert len(set(controls)) == len(controls)  # one control a question
    for q in controls:
        assert by_q.count(q) == 1  # and no sampled answer to the same question
    assert (
        KEY["template_sha256"]
        == fl.hashlib.sha256(fl.TEMPLATE.read_text(encoding="utf-8").encode()).hexdigest()
    )


def test_control_ok_refuses_links_and_article_names() -> None:
    gold = {"q": ()}
    one = {"id": "q", "answer": "a [Pasal 5]", "citations": [{"cited_as": ["[Pasal 5]"]}]}
    assert not fl.control_ok(one | {"answer": "a [Pasal 5](https://x)"}, gold)
    assert not fl.control_ok(one | {"answer": "Article 5 says a [Pasal 5]"}, gold)
    assert fl.control_ok(one | {"answer": "Article 50 says a [Pasal 5]"}, gold)


def test_reading_fail_sides_settled_and_not() -> None:
    pop = {"A": 40, "B": 160}
    # many misses, no false alarm: "misses", recall far below the bar, settled on both
    sample = (
        [r("A", "not_supported", True)] * 20
        + [r("B", "not_supported", False)] * 20
        + [r("B", "supported", False)] * 20
    )
    res = fl.reading(sample, pop, POSSIBLE)
    assert res["recall"] < 0.5
    assert res["reading"] == "misses"
    # recall just under the bar on few answers: "misses", not settled on recall
    near = (
        [r("A", "not_supported", True)] * 7
        + [r("B", "not_supported", False)] * 3
        + [r("B", "supported", False)] * 10
    )
    res = fl.reading(near, {"A": 7, "B": 13}, POSSIBLE)
    assert res["recall"] == 0.7
    assert res["reading"].startswith(
        "misses (not settled at this size: the 95% interval for recall "
    )
    # every flag a false alarm: "catches, but flags too many", settled
    noisy = (
        [r("A", "supported", True)] * 20
        + [r("A", "not_supported", True)] * 20
        + [r("B", "supported", False)] * 20
    )
    res = fl.reading(noisy, {"A": 40, "B": 40}, POSSIBLE)
    assert res["reading"] == "catches, but flags too many supported answers"


def test_unsure_flip_when_counted_as_supported() -> None:
    # unsure answers in A (all flagged): counted as supported they are false alarms
    sample = (
        [r("A", "not_supported", True)] * 10
        + [r("B", "supported", False)] * 30
        + [r("A", "unsure", True)] * 6
    )
    res = fl.reading(sample, {"A": 16, "B": 30}, POSSIBLE)
    assert res["unsure counted as not supported / as supported"] == [
        "fit as a screen",
        "catches, but flags too many supported answers",
    ]
    assert res["reading"].endswith("; depends on the 6 unsure answer(s)")


def test_interval_keeps_unsure_answers_in_their_stratum() -> None:
    """Six unsure answers in one stratum: the interval is centred on the point estimate
    (which keeps them in the stratum's weight), not on one that drops them."""
    sample = (
        [r("A", "not_supported", True)] * 8
        + [r("A", "supported", True)] * 4
        + [r("A", "unsure", True)] * 6
        + [r("B", "supported", False)] * 18
        + [r("B", "not_supported", False)] * 2
    )
    pop = {"A": 90, "B": 200}
    point = fl.estimate(sample, pop)["false_alarm"]
    lo, hi = fl.intervals(sample, pop, POSSIBLE, draws=4000)["false_alarm"]
    dropped = fl.estimate([x for x in sample if x["label"] != "unsure"], pop)["false_alarm"]
    centre = (lo + hi) / 2
    assert abs(centre - float(point)) < abs(centre - float(dropped))


def test_secondary_arm_reads_its_own_flags() -> None:
    res = fl.summarise(sheet_of(rows()), KEY, arms())
    primary = res["primary: more shown (S24s)"]
    secondary = res["secondary: S24o's check on the same answers"]
    # the person agrees with the primary, so S24o's check differs wherever its flags do
    assert secondary["per citation (check, person)"] != primary["per citation (check, person)"]
    assert (secondary["recall"], secondary["false_alarm"]) != (1.0, 0.0)


def test_reading_false_alarms_just_over_the_bar_not_settled() -> None:
    sample = (
        [r("A", "supported", True)] * 2
        + [r("A", "not_supported", True)] * 8
        + [r("B", "supported", False)] * 15
        + [r("B", "not_supported", False)] * 2
    )
    res = fl.reading(sample, {"A": 10, "B": 17}, POSSIBLE)
    assert res["false_alarm"] == 0.118
    assert res["reading"].startswith(
        "catches, but flags too many supported answers (not settled at this size: the 95% "
        "interval for recall and for the false-alarm rate"
    )


def test_registration_must_come_before_the_sheet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = repo_with_origin(tmp_path)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(fl, "CODE", ["code.py"])
    monkeypatch.setattr(fl, "PREREG", "prereg.md")
    Path("code.py").write_text("x = 1\n", "utf-8")
    Path("sheet.csv").write_text("a\n", "utf-8")
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-q", "-m", "code and sheet")
    sheet = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    Path("prereg.md").write_text("rule\n", "utf-8")
    run(repo, "git", "add", "prereg.md")
    run(repo, "git", "commit", "-q", "-m", "prereg written after the labels")
    with pytest.raises(SystemExit, match="first committed after the sheet"):
        fl.code_unchanged(sheet.strip())


def test_anchor_is_the_first_commit_that_adds_the_prereg(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deleted and added again later, with the code changed in between: still the first."""
    repo = repo_with_origin(tmp_path)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(fl, "CODE", ["code.py"])
    monkeypatch.setattr(fl, "PREREG", "prereg.md")
    Path("code.py").write_text("x = 1\n", "utf-8")
    Path("prereg.md").write_text("rule\n", "utf-8")
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-q", "-m", "registered")
    run(repo, "git", "rm", "-q", "prereg.md")
    run(repo, "git", "commit", "-q", "-m", "gone")
    Path("code.py").write_text("x = 2\n", "utf-8")
    Path("prereg.md").write_text("rule again\n", "utf-8")
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-q", "-m", "added again, with other code")
    with pytest.raises(SystemExit, match="between the registration"):
        fl.code_unchanged("HEAD")


def test_interval_end_compared_unrounded(monkeypatch: pytest.MonkeyPatch) -> None:
    sample = [r("A", "not_supported", True)] * 20 + [r("B", "supported", False)] * 30
    # a lower end of recall a hair above 11/15 (0.73333...) rounds to 0.733, below it
    monkeypatch.setattr(
        fl,
        "intervals",
        lambda *a, **k: {
            "recall": [0.73340, 1.0],
            "false_alarm": [0.0, 0.09996],
            "precision": None,
        },
    )
    res = fl.reading(sample, {"A": 20, "B": 30}, POSSIBLE)
    assert res["reading"] == "fit as a screen"  # settled: neither end crosses its bar
    assert res["ci95"]["recall"] == [0.733, 1.0]  # rounded only for the record


def test_frozen_code_includes_the_page_template() -> None:
    assert "scripts/flag_labels.html" in fl.CODE
    assert fl.PREREG == "docs/prereg-s24u-flag-labels.md"


REGISTRATION = "35a0451"  # the prereg's first commit (docs/preregistrations.md, S24u row)


def test_analysis_code_frozen_until_the_sheet_is_committed() -> None:
    """`analyse` refuses for good if any CODE path changed between the registration and the
    sheet's commit, so a session that edits them before the owner's sheet lands would block
    S24u silently. This fails first. Skipped where the registration commit isn't in the
    history (CI's shallow checkout): it guards local sessions, which run the full suite."""
    have = subprocess.run(
        ["git", "cat-file", "-e", f"{REGISTRATION}^{{commit}}"], cwd=ROOT, capture_output=True
    )
    if have.returncode:
        pytest.skip("registration commit not in this checkout (shallow clone)")
    if (ROOT / fl.SHEET_COPY).exists():
        pytest.skip("the sheet is committed: the freeze is checked by `analyse` itself")
    diff = subprocess.run(
        ["git", "diff", "--name-only", REGISTRATION, "--", *fl.CODE],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert diff.stdout == "", (
        "S24u's analysis code changed after its registration, before the owner's sheet: "
        f"revert these or S24u can never run:\n{diff.stdout}"
    )
