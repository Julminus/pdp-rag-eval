from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import ClassVar

import pytest
from evalkit.prompts import Prompt
from evalkit.providers.base import Completion, GenerationParams, Provider, ProviderError
from evalkit.schema import Suite

from pdp_rag_eval import chunking, cli, embed, generate, law, rerank, retrieval
from pdp_rag_eval.store import Hit

from .conftest import TEXT


def hit(pasal: int, ayat: int | None, text: str = "isi") -> Hit:
    cite = f"Pasal {pasal}" + (f" ayat ({ayat})" if ayat is not None else "")
    return Hit(cite, (pasal,), ayat, f"UU PDP {cite} (BAB I X)\n{text}", 0.9)


def window(*pasals: int) -> Hit:
    return Hit(f"Pasal {pasals[0]}-{pasals[-1]}", pasals, None, "Pasal 5 ... Pasal 6 ...", 0.5)


LAW = {5: {None}, 20: {1, 2}, 46: {1, 2, 3}}


def test_citations_parse_lenient_forms_and_flag_the_strict_one() -> None:
    cited, strict = generate.citations("A [Pasal 20 ayat 2]. B [Pasal 5]. C [Pasal 20 ayat 2].")
    assert cited == [(20, 2), (5, None)]
    assert strict
    cited, strict = generate.citations("A [Pasal 20 ayat (2), Pasal 46]. [sic] [lihat pasal 5]")
    assert cited == [(20, 2), (46, None), (5, None)]
    assert not strict  # two citations in one bracket, and a lowercase "pasal"
    assert generate.citations("Pasal 20 without brackets") == ([], True)
    # clause lists, point letters and definition numbers, as the generator wrote them
    cited, _ = generate.citations("[Pasal 46 ayat 1 dan 2] [Pasal 44 ayat (1), (3) and 4]")
    assert cited == [(46, 1), (46, 2), (44, 1), (44, 3), (44, 4)]
    cited, _ = generate.citations("[Pasal 43 ayat 1 b] [Pasal 1 nomor 5] [Pasal 20 dan 21]")
    assert cited == [(43, 1), (1, None), (20, None)]  # "dan 21" after no ayat isn't a clause


def test_refusal_in_either_language_anywhere_in_the_answer() -> None:
    assert generate.refused("Tidak ditemukan dalam UU PDP.")
    assert generate.refused("not found in the PDP law")
    assert generate.refused("Maaf. Tidak ditemukan dalam UU PDP")
    assert not generate.refused("Ditemukan dalam UU PDP [Pasal 5].")


def test_check_validity_grounding_and_gold() -> None:
    hits = [hit(20, 2), hit(5, None)]
    row = generate.check("X [Pasal 20 ayat 2] Y [Pasal 5]", hits, LAW, gold={20})
    assert row["valid"]
    assert row["grounded"]
    assert row["strict_format"]
    assert row["gold_cited"]
    assert row["citation_precision"] == 0.5
    assert not row["refused"]
    # another clause of a retrieved article wasn't retrieved itself
    other = generate.check("[Pasal 20 ayat 1]", hits, LAW, gold={20})
    assert (other["valid"], other["grounded"]) == (True, False)
    # ayat 1 exists but wasn't retrieved; Pasal 99 doesn't exist
    row = generate.check("[Pasal 20 ayat 1] [Pasal 99]", hits, LAW, gold={46})
    assert not row["valid"]
    assert not row["grounded"]
    assert not row["gold_cited"]
    assert row["citation_precision"] == 0.0
    # a clause that doesn't exist in an article without clauses
    assert not generate.check("[Pasal 5 ayat 1]", hits, LAW, gold=None)["valid"]
    # a window covers every clause of the articles in it
    assert generate.check("[Pasal 6 ayat 3]", [window(5, 6)], LAW, gold=None)["grounded"]
    no_cite = generate.check("Tidak ditemukan dalam UU PDP.", hits, LAW, gold={20})
    assert no_cite["refused"]
    assert no_cite["citation_precision"] is None
    assert "gold_cited" not in generate.check("x", hits, LAW, gold=None)


def test_definition_citations_read_a_bare_pasal_n_as_pasal_1(pasals: list[law.Pasal]) -> None:
    n = generate.definition_count(pasals)
    assert n == 11
    law_ = generate.clause_index(pasals)
    hits = [hit(1, None), hit(19, None)]
    off = generate.check("[Pasal 10]", hits, law_, gold={1})
    assert (off["cited"], off["grounded"], off["gold_cited"]) == (["Pasal 10"], False, False)
    assert "read_as_definition" not in off  # off by default: rows as recorded
    on = generate.check("x [Pasal 10] y [Pasal 1] z [Pasal 19]", hits, law_, {1}, n)
    assert on["cited"] == ["Pasal 1", "Pasal 19"]  # repeats dropped
    assert on["grounded"]
    assert on["valid"]
    assert on["gold_cited"]
    assert on["read_as_definition"] == [10]
    # a genuine Pasal N stays: Pasal 5 was in the context, so it's Pasal 5 even with Pasal 1
    genuine = generate.check("[Pasal 5]", [hit(1, None), hit(5, None)], law_, {5}, n)
    assert genuine["cited"] == ["Pasal 5"]
    assert genuine["gold_cited"]
    assert genuine["read_as_definition"] == []
    # and so does one a window covers ("Pasal 4-12" covers Pasal 10)
    covered = generate.check("[Pasal 10]", [hit(1, None), window(*range(4, 13))], law_, {1}, n)
    assert covered["cited"] == ["Pasal 10"]
    # a clause of Pasal 5 shown is Pasal 5 shown
    clause = generate.check("[Pasal 5]", [hit(1, None), hit(5, 1)], law_, None, n)
    assert clause["cited"] == ["Pasal 5"]
    # only a single bare article: a range names articles, even with Pasal 1 and 6 shown and
    # gold {5, 7}, where reading it would turn a right citation wrong
    ranged = generate.check("[Pasal 5-7]", [hit(1, None), hit(6, None)], law_, {5, 7}, n)
    assert ranged["cited"] == ["Pasal 5", "Pasal 6", "Pasal 7"]
    assert ranged["gold_cited"]
    assert ranged["read_as_definition"] == []
    # a bare N inside a range too stays ([Pasal 5] alone would be read)
    assert generate.check("[Pasal 5] [Pasal 4-6]", hits, law_, None, n)["read_as_definition"] == []
    # a bare N the answer also cites with a clause means the article
    both = generate.check("[Pasal 5] [Pasal 5 ayat 1]", hits, law_, None, n)
    assert both["cited"] == ["Pasal 5", "Pasal 5 ayat 1"]
    assert both["read_as_definition"] == []
    for answer, shown in (
        ("[Pasal 10]", [hit(19, None)]),  # Pasal 1 wasn't in the context
        ("[Pasal 10 ayat 1]", hits),  # a clause: not a definition number
        ("[Pasal 12]", hits),  # past the last definition
        ("Pasal 10 tanpa kurung", hits),  # not a citation at all
    ):
        assert not generate.check(answer, shown, law_, None, n)["read_as_definition"]
    # a window over Pasal 1 counts as Pasal 1 in the context
    assert generate.check("[Pasal 7]", [window(1, 2, 3, 4)], law_, None, n)["cited"] == ["Pasal 1"]


def test_definition_clauses_read_pasal_1_ayat_n_when_definition_n_was_shown(
    pasals: list[law.Pasal],
) -> None:
    starts = generate.definition_starts(pasals)
    assert len(starts) == generate.definition_count(pasals) == 11
    assert starts[9] == "10. Organisasi Internasional adalah"
    law_ = generate.clause_index(pasals)
    p1 = next(c for c in chunking.structural(pasals) if c.pasals == (1,))
    whole = Hit(p1.citation, (1,), None, p1.text, 0.9)
    off = generate.check("[Pasal 1 ayat 7]", [whole], law_, gold={1})
    assert (off["cited"], off["valid"], off["gold_cited"]) == (["Pasal 1 ayat 7"], False, True)
    assert "read_clause_as_definition" not in off  # off by default: rows as recorded
    on = generate.check("[Pasal 1 ayat 7] [Pasal 1 ayat 8]", [whole], law_, {1}, 0, starts)
    assert on["cited"] == ["Pasal 1"]
    assert on["valid"]
    assert on["read_clause_as_definition"] == [7, 8]
    # a window holding definitions 1-9 only: 7 is read, 10 isn't; whitespace doesn't matter
    head = Hit("Pasal 1", (1,), None, " ".join(whole.text.split("10. ")[0].split()), 0.5)
    part = generate.check("[Pasal 1 ayat 7] [Pasal 1 ayat 10]", [head], law_, None, 0, starts)
    assert part["cited"] == ["Pasal 1", "Pasal 1 ayat 10"]
    assert not part["valid"]
    # untouched: no Pasal 1 shown (another article's "7." point doesn't count), past the
    # last definition, another article's clause, and a bare Pasal N (S24i's form)
    other = hit(2, 1, "1. di wilayah hukum 7. Setiap Orang adalah orang perseorangan")
    for answer, shown in (
        ("[Pasal 1 ayat 7]", [other]),
        ("[Pasal 1 ayat 12]", [whole]),
        ("[Pasal 20 ayat 2]", [whole, hit(20, 2)]),
        ("[Pasal 7]", [whole]),
    ):
        row = generate.check(answer, shown, law_, None, 0, starts)
        assert not row["read_clause_as_definition"], answer
    # both rules together, each on its own form
    both = generate.check("[Pasal 10] [Pasal 1 ayat 7]", [whole], law_, {1}, 11, starts)
    assert both["cited"] == ["Pasal 1"]
    assert (both["read_as_definition"], both["read_clause_as_definition"]) == ([10], [7])


def test_context_labels_replace_the_header_line() -> None:
    ctx = generate.context([hit(20, 2, "Pengendali wajib ..."), window(5, 6)])
    assert ctx.startswith("[Pasal 20 ayat 2]\nPengendali wajib ...\n\n[Pasal 5-6]\nPasal 5")
    assert "UU PDP" not in ctx


def test_cases_are_valid_evalkit_cases_in_the_questions_language() -> None:
    suite = Suite.model_validate(
        {"name": "t", "cases": [generate.case("en-1", "en", "When?", [hit(76, None)], ["a"])]}
    )
    [c] = suite.cases
    assert c.system == generate.SYSTEM["en"]
    assert generate.REFUSAL["en"] in c.system
    assert c.expected_language == "en"  # evalkit adds the language check by itself
    assert c.context == "[Pasal 76]\nisi"


def test_compare_adds_one_instruction_and_keeps_the_reply_form() -> None:
    for lang in ("id", "en"):
        default, compare = generate.SYSTEM[lang], generate.SYSTEM_COMPARE[lang]
        assert compare.replace(f" {generate.COMPARE[lang]}", "") == default
        assert compare.endswith(generate.REFUSAL[lang])  # the refusal line stays last
        assert "[Pasal 20 ayat 2]" in compare
    c = generate.case("en-1", "en", "When?", [hit(76, None)], ["a"], compare=True)
    assert c["system"] == generate.SYSTEM_COMPARE["en"]
    assert (
        generate.case("en-1", "en", "When?", [hit(76, None)], ["a"])["system"]
        == (generate.SYSTEM["en"])
    )


def test_sentences_adds_one_instruction_before_the_refusal_line() -> None:
    for lang in ("id", "en"):
        sentences = generate.system(lang, sentences=True)
        assert sentences.replace(f" {generate.SENTENCES[lang]}", "") == generate.SYSTEM[lang]
        assert sentences.endswith(generate.REFUSAL[lang])
        both = generate.system(lang, compare=True, sentences=True)
        assert both.replace(f" {generate.SENTENCES[lang]}", "") == generate.SYSTEM_COMPARE[lang]
    c = generate.case("en-1", "en", "When?", [hit(76, None)], ["a"], sentences=True)
    assert c["system"] == generate.system("en", sentences=True)


def test_cited_sentences_adds_its_own_instruction_and_keeps_the_brackets() -> None:
    for lang in ("id", "en"):
        cited = generate.system(lang, cited=True)
        assert cited.replace(f" {generate.CITED_SENTENCES[lang]}", "") == generate.SYSTEM[lang]
        assert cited.endswith(generate.REFUSAL[lang])
        assert generate.SENTENCES[lang] not in cited  # not --sentences plus a line
        assert "[Pasal 20 ayat 2]" in generate.CITED_SENTENCES[lang]
    c = generate.case("id-1", "id", "Kapan?", [hit(76, None)], ["a"], cited=True)
    assert c["system"] == generate.system("id", cited=True)


def test_cite_pasal_1_adds_only_its_instruction() -> None:
    for lang in ("id", "en"):
        on = generate.system(lang, pasal_1=True)
        assert on.replace(f" {generate.CITE_PASAL_1[lang]}", "") == generate.SYSTEM[lang]
        assert on.endswith(generate.REFUSAL[lang])  # before the refusal line
        assert "[Pasal 1]" in generate.CITE_PASAL_1[lang]
    c = generate.case("en-1", "en", "What is?", [hit(1, None)], ["a"], pasal_1=True)
    assert c["system"] == generate.system("en", pasal_1=True)


def test_calibrate_refusal_and_its_control_add_only_their_sentence() -> None:
    for lang in ("id", "en"):
        for flag, extra in (
            ("calibrate", generate.CALIBRATE_REFUSAL),
            ("control", generate.CONTROL_SENTENCE),
        ):
            on = generate.system(lang, **{flag: True})
            assert on.replace(f" {extra[lang]}", "") == generate.SYSTEM[lang]
            assert on.endswith(generate.REFUSAL[lang])  # before the refusal line
        # the placebo matches the sentence it controls for in words, and nearly in length
        calibrate, control = generate.CALIBRATE_REFUSAL[lang], generate.CONTROL_SENTENCE[lang]
        assert len(calibrate.split()) == len(control.split()) == 26
        assert abs(len(calibrate) - len(control)) <= 5
        assert not any(w in control.lower() for w in ("refus", "tolak", "jawab", "answer", "cit"))
    c = generate.case("en-1", "en", "What is?", [hit(1, None)], ["a"], control=True)
    assert c["system"] == generate.system("en", control=True)


def test_neighbours_show_each_article_once_in_rank_order(pasals: list[law.Pasal]) -> None:
    clauses = chunking.structural(pasals)
    top = [hit(46, 2), hit(5, None), hit(46, 1)]
    shown = generate.with_neighbours(top, clauses)
    assert [generate.label(h) for h in shown] == [
        "Pasal 46 ayat 1",
        "Pasal 46 ayat 2",
        "Pasal 46 ayat 3",
        "Pasal 5",
    ]
    assert shown[1] is top[0]  # a retrieved clause keeps its hit (and score)
    assert shown[0] is top[2]
    assert shown[2].score == 0.0  # a neighbour only fills in the article
    assert shown[2].text == next(c.text for c in clauses if c.citation == "Pasal 46 ayat (3)")
    assert generate.with_neighbours([], clauses) == []


def test_the_unanswerable_set_loads_and_none_of_its_topics_is_in_the_law(
    pasals: list[law.Pasal],
) -> None:
    rows = generate.load_unanswerable(cli.DEFAULT_UNANSWERABLE)
    assert len(rows) == 10
    assert {r.lang for r in rows} == {"id", "en"}
    text = TEXT.read_text(encoding="utf-8").lower()
    for word in ("paspor", "pajak", "gdpr", "cuti", "upah", "ppn", "spt", "eropa"):
        assert word not in text


def test_unknown_language_in_the_unanswerable_set(tmp_path: Path) -> None:
    path = tmp_path / "u.yaml"
    path.write_text('questions:\n  - {id: x, lang: fr, question: "?"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="unknown lang for x"):
        generate.load_unanswerable(path)


class Scripted(Provider):
    """Answers every question with one cited sentence (or the refusal for unanswerable
    ones), and grades every answer as a judge would, in evalkit's reply shape."""

    name = "scripted"
    supported_params = frozenset({"temperature", "seed", "max_tokens"})

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        if prompt.system and "impartial evaluator" in prompt.system:
            text = json.dumps(
                {
                    "rationale": "fine",
                    "scores": dict.fromkeys(generate.DIMENSIONS, 4),
                    "failure_modes": [],
                }
            )
        elif "GDPR" in prompt.user:
            text = generate.REFUSAL["en"]
        else:
            first = prompt.user.split("[", 1)[1].split("]", 1)[0]  # the first context label
            text = f"The law says so [{first}]."
        return Completion(text=text, model=self.model, finish_reason="stop")


@pytest.mark.postgres
def test_generate_end_to_end(
    empty_db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    common = ["--embedder", "fake-hash", "--database-url", empty_db, "--cache", str(tmp_path)]
    assert cli.main(["ingest", "--strategies", "structural", "--text", str(TEXT), *common]) == 0
    golden = tmp_path / "q.yaml"
    golden.write_text(
        "questions:\n"
        '  - {id: en-1, lang: en, question: "pemberitahuan kegagalan pelindungan?", type: obligation,'
        ' gold: [{pasal: 46, ayat: 1}], support: "paling lambat 3 x 24"}\n',
        encoding="utf-8",
    )
    unanswerable = tmp_path / "u.yaml"
    unanswerable.write_text(
        'questions:\n  - {id: un-1, lang: en, question: "GDPR fine?"}\n', encoding="utf-8"
    )
    monkeypatch.setattr(cli, "make_provider", lambda spec: Scripted(spec))
    out = tmp_path / "r.json"
    args = ["generate", "--golden", str(golden), "--unanswerable", str(unanswerable)]
    args += ["--runs", str(tmp_path / "runs"), "--out", str(out), *common]
    assert cli.main(args) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    q, u = report["questions"]["en-1"], report["questions"]["un-1"]
    assert q["error"] is None, q["error"]
    assert q["answer"].startswith("The law says so [Pasal ")
    assert q["cited"] == [q["context"][0]]
    assert q["grounded"]
    assert q["valid"]
    assert q["judge"] == dict.fromkeys(generate.DIMENSIONS, 4)
    assert q["language_check"] == "pass"
    assert u["refused"]
    assert u["cited"] == []
    s = report["summary"]
    assert s["answerable"]["refused"] == 0.0
    assert s["answerable"]["cites"] == 1.0
    assert s["unanswerable"]["refused"] == 1.0
    assert s["unanswerable"]["cites"] is None
    assert s["answerable"]["faithfulness"] == 4.0
    assert "gold_cited" not in s["unanswerable"]
    assert report["retrieval"]["reranker"] is None
    # the same with the reranker: its contexts come from reordering the top 20
    reranked = tmp_path / "rr.json"
    args = [*args[: args.index("--out")], "--out", str(reranked), *common]
    assert cli.main([*args, "--rerank", "fake-overlap", "--num-ctx", "8192"]) == 0
    report = json.loads(reranked.read_text(encoding="utf-8"))
    assert report["retrieval"]["reranker"] == "fake-overlap"
    # the context is the reranker's order of the retriever's top 20, not the top 5 itself
    r = retrieval.Retriever(
        "structural",
        chunking.chunk(law.load(TEXT), "structural"),
        embed.make("fake-hash", tmp_path),
        empty_db,
    )
    question = "pemberitahuan kegagalan pelindungan?"
    top20 = r.search(question, "dense", rerank.CANDIDATES)
    expected = [
        generate.label(h) for h in rerank.rerank(rerank.OverlapReranker(), question, top20, 5)
    ]
    assert report["questions"]["en-1"]["context"] == expected
    assert expected != [generate.label(h) for h in top20[:5]]  # so the check can tell them apart


class Recording(Scripted):
    """Scripted, and keeps the generator's system prompts."""

    systems: ClassVar[list[str]] = []

    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        if prompt.system and "impartial evaluator" not in prompt.system:
            Recording.systems.append(prompt.system)
        return await super().generate(prompt, params)


@pytest.mark.postgres
def test_generate_reads_every_score_the_rerank_script_cached(
    empty_db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # S24f: scripts/rerank_cache.py retrieves exactly what `generate --rerank` will, so the
    # generate process never loads the reranker's model (torch)
    common = ["--embedder", "fake-hash", "--database-url", empty_db, "--cache", str(tmp_path)]
    assert cli.main(["ingest", "--strategies", "structural", "--text", str(TEXT), *common]) == 0
    scripts = Path(__file__).parent.parent / "scripts"
    spec = importlib.util.spec_from_file_location("rerank_cache", scripts / "rerank_cache.py")
    assert spec is not None
    assert spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    golden = scripts.parent / "data/golden/heldout.yaml"
    assert script.main(golden, tmp_path, "fake-overlap", "fake-hash", empty_db) == 50

    def loaded(*_: object) -> list[float]:
        raise AssertionError("generate scored a pair the script didn't cache")

    monkeypatch.setattr(rerank.OverlapReranker, "scores", loaded)
    monkeypatch.setattr(cli, "make_provider", lambda spec: Recording(spec))
    monkeypatch.setattr(Recording, "systems", [])
    out = tmp_path / "g.json"
    args = ["generate", "--golden", str(golden), "--rerank", "fake-overlap"]
    assert cli.main([*args, "--runs", str(tmp_path / "r"), "--out", str(out), *common]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["retrieval"]["reranker"] == "fake-overlap"


@pytest.mark.postgres
def test_generate_variants_end_to_end(
    empty_db: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    common = ["--embedder", "fake-hash", "--database-url", empty_db, "--cache", str(tmp_path)]
    assert cli.main(["ingest", "--strategies", "structural", "--text", str(TEXT), *common]) == 0
    unanswerable = tmp_path / "u.yaml"
    unanswerable.write_text(
        'questions:\n  - {id: un-1, lang: en, question: "GDPR fine?"}\n', encoding="utf-8"
    )
    monkeypatch.setattr(cli, "make_provider", lambda spec: Recording(spec))
    monkeypatch.setattr(Recording, "systems", [])
    args = ["generate", "--unanswerable", str(unanswerable), "--runs", str(tmp_path / "r")]
    plain, compared, widened, full = (tmp_path / f"{n}.json" for n in ("p", "c", "n", "s"))
    assert cli.main([*args, *common, "--out", str(plain)]) == 0
    assert set(Recording.systems) == set(generate.SYSTEM.values())  # both languages' prompts
    Recording.systems.clear()
    assert cli.main([*args, *common, "--out", str(compared), "--compare"]) == 0
    assert set(Recording.systems) == set(generate.SYSTEM_COMPARE.values())
    Recording.systems.clear()
    assert cli.main([*args, *common, "--out", str(widened), "--neighbours"]) == 0
    assert set(Recording.systems) == set(generate.SYSTEM.values())  # the default prompt
    Recording.systems.clear()
    assert cli.main([*args, *common, "--out", str(full), "--sentences"]) == 0
    assert set(Recording.systems) == {
        generate.system(lang, sentences=True) for lang in ("id", "en")
    }
    Recording.systems.clear()
    cited_out = tmp_path / "cs.json"
    assert cli.main([*args, *common, "--out", str(cited_out), "--cited-sentences"]) == 0
    assert set(Recording.systems) == {generate.system(lang, cited=True) for lang in ("id", "en")}
    cs = json.loads(cited_out.read_text(encoding="utf-8"))
    assert cs["variants"] == ["cited-sentences"]
    Recording.systems.clear()
    pasal_1_out = tmp_path / "p1.json"
    assert cli.main([*args, *common, "--out", str(pasal_1_out), "--cite-pasal-1"]) == 0
    assert set(Recording.systems) == {generate.system(lang, pasal_1=True) for lang in ("id", "en")}
    assert json.loads(pasal_1_out.read_text(encoding="utf-8"))["variants"] == ["cite-pasal-1"]
    for flag, kw in (("calibrate-refusal", "calibrate"), ("control-sentence", "control")):
        Recording.systems.clear()
        out = tmp_path / f"{kw}.json"
        assert cli.main([*args, *common, "--out", str(out), f"--{flag}"]) == 0
        assert set(Recording.systems) == {
            generate.system(lang, **{kw: True}) for lang in ("id", "en")
        }
        assert json.loads(out.read_text(encoding="utf-8"))["variants"] == [flag]
    read_out = tmp_path / "dc.json"
    assert cli.main([*args, *common, "--out", str(read_out), "--definition-citations"]) == 0
    dc = json.loads(read_out.read_text(encoding="utf-8"))
    assert dc["variants"] == ["definition-citations"]
    assert all("read_as_definition" in r for r in dc["questions"].values() if r["answer"])
    assert not any("read_as_definition" in r for r in cs["questions"].values())
    clause_out = tmp_path / "dcl.json"
    assert cli.main([*args, *common, "--out", str(clause_out), "--definition-clauses"]) == 0
    dcl = json.loads(clause_out.read_text(encoding="utf-8"))
    assert dcl["variants"] == ["definition-clauses"]
    assert all("read_clause_as_definition" in r for r in dcl["questions"].values() if r["answer"])
    p, c, n, s = (
        json.loads(f.read_text(encoding="utf-8")) for f in (plain, compared, widened, full)
    )
    assert "variants" not in p  # the default report is as before
    assert c["variants"] == ["compare"]
    assert n["variants"] == ["neighbours"]
    assert s["variants"] == ["sentences"]
    assert all(s["questions"][i]["context"] == r["context"] for i, r in p["questions"].items())
    # the same retrieval; the neighbours run shows every clause of each retrieved article
    clauses = chunking.structural(law.load(TEXT))
    article = {generate.label(x): x.pasals[0] for x in clauses}
    for i, row in n["questions"].items():
        top = p["questions"][i]["context"]
        assert row["gold_clause_retrieved"] == p["questions"][i]["gold_clause_retrieved"]
        assert set(top) <= set(row["context"])
        wanted = {article[t] for t in top}
        assert sorted(row["context"]) == sorted(c for c, a in article.items() if a in wanted)
        assert row["grounded"]  # the cited first label is in what the model was shown
        if row["answerable"]:  # the summary splits on what was shown, not retrieved
            assert row["gold_clause_shown"] >= row["gold_clause_retrieved"]
    # some first shown label (the one cited) wasn't retrieved, so "grounded" counts neighbours
    assert any(
        row["context"][0] not in p["questions"][i]["context"] for i, row in n["questions"].items()
    )
    assert any(
        r["gold_clause_shown"] and not r["gold_clause_retrieved"]
        for r in n["questions"].values()
        if r["answerable"]
    )
    shown = sum(bool(r["gold_clause_shown"]) for r in n["questions"].values() if r["answerable"])
    assert n["summary"]["answerable, gold clause in context"]["n"] == shown
    assert "gold_clause_shown" not in p["questions"]["un-1"]
    # windows have no articles to fill in
    capsys.readouterr()
    assert cli.main([*args, *common, "--neighbours", "--strategy", "fixed-256"]) == 1
    assert "--neighbours needs clause chunks" in capsys.readouterr().err


class Failing(Scripted):
    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        if "GDPR" in prompt.user:
            raise ProviderError("model went away", retryable=False)
        return await super().generate(prompt, params)


class JudgeFailing(Scripted):
    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        if "GDPR" in prompt.user and prompt.system and "impartial evaluator" in prompt.system:
            raise ProviderError("judge went away", retryable=False)
        return await super().generate(prompt, params)


@pytest.mark.postgres
@pytest.mark.parametrize("provider", [Failing, JudgeFailing])
def test_generate_exits_1_when_an_answer_or_a_grade_is_missing(
    provider: type[Scripted], empty_db: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    common = ["--embedder", "fake-hash", "--database-url", empty_db, "--cache", str(tmp_path)]
    assert cli.main(["ingest", "--strategies", "structural", "--text", str(TEXT), *common]) == 0
    unanswerable = tmp_path / "u.yaml"
    unanswerable.write_text(
        'questions:\n  - {id: un-1, lang: en, question: "GDPR fine?"}\n', encoding="utf-8"
    )
    monkeypatch.setattr(cli, "make_provider", lambda spec: provider(spec))
    args = ["generate", "--unanswerable", str(unanswerable), "--runs", str(tmp_path / "r")]
    assert cli.main([*args, *common]) == 1


def test_window_labels_cite_every_article_in_the_range() -> None:
    cited, strict = generate.citations("[Pasal 10-12] [Pasal 20 \u2013 21 ayat 2]")
    assert cited == [(10, None), (11, None), (12, None), (20, 2), (21, 2)]
    assert not strict  # the en dash, and a clause on a range
    assert generate.citations("[Pasal 10-15]") == ([(p, None) for p in range(10, 16)], True)
    # reversed or implausibly wide: two citations, never a million
    assert generate.citations("[Pasal 15-10]")[0] == [(15, None), (10, None)]
    assert generate.citations("[Pasal 1-999999]")[0] == [(1, None), (999999, None)]
    # MAX_SPAN is a count of articles: 1-20 is 20 of them, 1-21 (21 articles) is two citations
    assert generate.citations("[Pasal 1-20]")[0] == [(p, None) for p in range(1, 21)]
    assert generate.citations("[Pasal 1-21]")[0] == [(1, None), (21, None)]


def row(**kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "answer": "x",
        "refused": False,
        "cited": ["Pasal 5"],
        "valid": True,
        "grounded": True,
        "strict_format": True,
        "gold_cited": True,
        "citation_precision": 1.0,
        "language_check": "pass",
        "judge": dict.fromkeys(generate.DIMENSIONS, 4),
        "judge_error": None,
    }
    return {**base, **kw}


def test_summary_denominators() -> None:
    rows = [
        row(),  # cited, valid, gold
        row(valid=False, gold_cited=False, citation_precision=0.0, language_check="skip"),
        row(cited=[], valid=True, grounded=True, gold_cited=False, citation_precision=None),
        row(
            refused=True,
            cited=[],
            gold_cited=False,
            citation_precision=None,
            judge=dict.fromkeys(generate.DIMENSIONS, 1),
        ),
        row(answer=None, refused=None, judge=None, judge_error="judge failed"),
    ]
    s = cli._summarize(rows)
    assert s["n"] == 5
    assert s["errors"] == 1
    assert s["refused"] == 0.25  # 1 of the 4 answers
    assert s["cites"] == round(2 / 3, 3)  # over the 3 that aren't refusals
    assert s["valid"] == 0.5  # over the 2 that cite
    assert s["gold_cited"] == round(1 / 3, 3)  # over the 3 answered
    assert s["citation_precision"] == 0.5  # over the 2 that cite
    assert s["language_ok"] == 1.0  # the skip isn't counted
    assert s["faithfulness"] == 4.0  # the refusal's 1 isn't averaged in
    assert s["judge_errors"] == 1


class Long(Scripted):
    async def generate(self, prompt: Prompt, params: GenerationParams) -> Completion:
        done = await super().generate(prompt, params)
        return done.model_copy(update={"input_tokens": 3900, "output_tokens": 10})


@pytest.mark.postgres
def test_generate_warns_near_the_context_limit(
    empty_db: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    common = ["--embedder", "fake-hash", "--database-url", empty_db, "--cache", str(tmp_path)]
    assert cli.main(["ingest", "--strategies", "structural", "--text", str(TEXT), *common]) == 0
    unanswerable = tmp_path / "u.yaml"
    unanswerable.write_text(
        'questions:\n  - {id: un-1, lang: en, question: "GDPR fine?"}\n', encoding="utf-8"
    )
    monkeypatch.setattr(cli, "make_provider", lambda spec: Long(spec))
    args = ["generate", "--unanswerable", str(unanswerable), "--runs", str(tmp_path / "r")]
    assert cli.main([*args, *common]) == 0
    err = capsys.readouterr().err
    assert "warning: a generator request used about 3910 of 4,096 tokens" in err
