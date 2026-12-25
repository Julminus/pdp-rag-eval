# The law's text

Where the text comes from, the six corrections, and the README's former note on what has changed
in the law since ([`law-status.md`](law-status.md) has the sources). This was
moved here from the README on 2026-12-25, word for word apart from link targets, so "this
README", "above", "below" and "What's next" mean the README as it was then (What's next is now in
the [build log](build-log.md#whats-next-as-the-readme-had-it-until-2026-12-25)).

## The text, and the six corrections

The official copy (JDIH BPK, `peraturan.bpk.go.id`) is a scanned PDF whose text layer is
OCR full of errors ("pernmsesan", "pedanjian", "Pasa722"). Indonesian Wikisource has a
proofread transcription of the same scan, so `pdp-rag fetch` takes the text from there
(revision 102352) and rebuilds the legal numbering from the page's lists: on Wikisource
the "(2)" of an ayat and the "a." of a point live in HTML list counters, not in the text.

A cross-check of every article against the official scan's OCR, counting clauses and
points, found where the transcription differs from the law. (A seventh suspect, Pasal 1
point 9 split over two lines, turned out to be this project's converter keeping a newline
inside one list item; the converter was fixed instead.) The fixes are data, in
[`src/pdp_rag_eval/corrections.json`](../src/pdp_rag_eval/corrections.json), each with its
evidence; each must match exactly once, or loading fails.

| Pasal | The transcription | The official text |
|---|---|---|
| 4 ayat (3) | points a-e, "kewarganegaraan" missing | a-f, c is "kewarganegaraan" (checked on the scan's image: the OCR had dropped the word too) |
| 20 ayat (2) | points c and d merged, so d-f read as c-e | a-f |
| 10 ayat (1) | "mengajukan pengambilan keberatan atas tindakan keputusan" | "mengajukan keberatan atas tindakan pengambilan keputusan" |
| 16 ayat (1) | "penyebarluasan, pengungkapan" | "penyebarluasan, atau pengungkapan" |
| 21 ayat (1) | point f without "; dan" | "...; dan" |
| 33 | "kesehatan, fisik" | "kesehatan fisik" |

The two structural ones would have made an answer cite the wrong point: Wikisource's
"Pasal 20 ayat (2) huruf d" is the law's huruf e. Two more possible slips (Pasal 16 ayat
(2) huruf a, Pasal 21 ayat (1) huruf e) could not be read in the OCR and are left as they
are. Statutes are not copyrighted in Indonesia (UU No. 28 Tahun 2014, Pasal 42), so the
text is in the repository: [`data/uu-27-2022.txt`](../data/uu-27-2022.txt).

That file is Wikisource's text as it is; the corrections are applied when it is loaded, and
have been since the first commit, so every number in this README (and the gate's
recording) is on the corrected law. Read on its own, the file still shows Pasal 20 ayat (2)
c and d on one line, which a review on 2026-12-12 took for an open defect. A scan of the
whole law for a point run into another (text after a semicolon beyond a closing "dan" or
"atau", or a point's marker inside a line) finds that one place in the transcription and
none after the corrections; a test keeps it that way. The official scan (page 11) has c
and d as two points. A second test checks that every clause's point letters run a, b, c…
and its numbered points 1, 2, 3… (again under each letter) with no gap; the loader already
requires Pasal 1 to 76 and each article's ayat (1) to (n) in order. It finds no gap, in the
transcription or after the corrections: the two missing points (Pasal 4 and 20) left the
letters after them shifted up, not skipped, so this check would not have found them.

What the Pasal 20 correction does to retrieval, measured by re-running the matrix without
it (`uv run python scripts/without_correction.py 20`,
[`docs/results/without-p20.json`](results/without-p20.json)): on clauses, nothing in
five cells, and in hybrid+rerank one question at hit@5 (id-25, a Pasal 55 question:
Pasal 20 ayat (2) is in neither run's top 5, but its changed text and word counts shifted
the edge of the 20 candidates the reranker reorders); the two Pasal 20 questions (id-16,
en-09) don't move in any clause cell. On word windows, the one word the correction adds
("d.") shifts every later window by one word. The dense, reranked and hybrid cells' hit@k
counts move by 1 to 4 of 60 (up to 4 more hits without the correction, up to 2 fewer;
fixed-256/hybrid hit@5: 50 with it, 54 without), and up to 9 questions change in one cell.
en-09, a Pasal 20 question, is among them: in 6 window cells it hits at some k without the
correction and misses with it; the windows hold the same words apart from that "d.", so
this is where their boundaries fall, not a cost of the correction.
So a difference of a few questions between window cells can come from where the windows
happen to fall. (With the corrections, a re-run on 2026-12-13
reproduced [`docs/results/matrix-s22.json`](results/matrix-s22.json) exactly: all 18
cells, every question's top 5.)

## The law as enacted, and what is superseded

- **The law as enacted in 2022, not as it stands now** (checked 2026-12-21 by Claude, not a
  lawyer; [sources, quotes and affected questions](law-status.md)). Two passages of the
  text the assistant answers from are superseded:
  - **When a data protection officer is required, Pasal 53 ayat (1).** On 2025-07-30 the
    Constitutional Court (Putusan MK No. 151/PUU-XXII/2024) declared the word "dan" (and) at
    the end of letter b to have no binding force "sepanjang tidak dimaknai 'dan/atau'" (own
    translation: as long as it is not read as "and/or"). The corpus still says "dan", which can
    be read as needing all three conditions; now meeting any one is enough. This touches id-24.
  - **The maximum criminal fines, Pasal 67 and 68.** Since 2026-01-02, UU No. 1 Tahun 2026 sets
    them at "kategori IV" (Pasal 67) and "kategori V" (Pasal 68) of the new Criminal Code,
    Rp200 million and Rp500 million for a person. The corpus still says Rp4 to 6 billion. The
    prison terms are unchanged. This touches id-29, and ho-en-14 and ho-id-20 of the held-out
    40.

  An answer that repeats the old wording is right about this corpus and wrong about today's
  law; the scores here measure only the first. The clauses the golden set points to are still
  the right ones. The new Criminal Code also has general rules that bear on the law's criminal
  articles without changing their text, such as administrative sanctions first
  ([section 3](law-status.md#3-criminal-code-rules-that-bear-on-the-criminal-articles-since-2026-01-02)).
  The implementing regulation (PP No. 33 Tahun 2026, reported to take effect on
  2027-01-16) is not in the corpus either.
