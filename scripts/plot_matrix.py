"""The S22 chart: hit@3 for every chunking x retriever, without and with the reranker, the
chance floor of each chunking, and what the top 5 costs in words.

    uv run --with matplotlib python scripts/plot_matrix.py

Reads docs/results/matrix-s22.json, writes docs/img/matrix-s22.png. Colours are the first
two slots of a validated categorical palette (both pass the colour-vision checks on the
light surface); the marker shape (hollow / filled) repeats the encoding, so colour is never
the only cue.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parent.parent
OFF, ON = "#2a78d6", "#eb6834"
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
CHUNKS = {"structural": "clause", "fixed-256": "256 words", "fixed-512": "512 words"}
RETRIEVERS = ("dense", "bm25", "hybrid")


def main() -> None:
    report = json.loads((ROOT / "docs/results/matrix-s22.json").read_text(encoding="utf-8"))
    results, chance = report["results"], report["chance"]
    rows = [(s, r) for s in CHUNKS for r in RETRIEVERS]

    fig, ax = plt.subplots(figsize=(8.6, 5.6), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for y, (s, r) in enumerate(rows):
        off = results[f"{s}/{r}"]["overall"]
        on = results[f"{s}/{r}+rerank"]["overall"]
        a, b = off["hit@3"], on["hit@3"]
        ax.plot([a, b], [y, y], color=MUTED, lw=1.2, zorder=1)
        ax.scatter([a], [y], s=70, facecolor=SURFACE, edgecolor=OFF, lw=2, zorder=3)
        ax.scatter([b], [y], s=70, color=ON, edgecolor=SURFACE, lw=2, zorder=4)
        ax.plot([chance[s]["hit@3"]] * 2, [y - 0.28, y + 0.28], color=MUTED, lw=2, zorder=2)
        words = round(on["context_words@5"], -1)
        ax.text(1.02, y, f"{words:,.0f}", va="center", ha="left", color=MUTED, fontsize=9,
                transform=ax.get_yaxis_transform())  # fmt: skip
    ax.set_yticks(range(len(rows)), [f"{CHUNKS[s]} · {r}" for s, r in rows], color=INK)
    ax.invert_yaxis()
    for y in (2.5, 5.5):
        ax.axhline(y, color=GRID, lw=1)
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of the 60 questions with a gold article in the top 3 (hit@3)",
                  color=INK)  # fmt: skip
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    label = "words in the\ntop 5 (reranked)"
    ax.text(1.045, len(rows) - 0.4, label, ha="left", va="top", color=MUTED, fontsize=9,
            transform=ax.get_yaxis_transform())  # fmt: skip
    legend = [
        Line2D(
            [], [], ls="", marker="o", ms=8, mfc=SURFACE, mec=OFF, mew=2, label="retriever alone"
        ),
        Line2D([], [], ls="", marker="o", ms=8, color=ON, label="+ reranker (bge-reranker-v2-m3)"),
        Line2D([], [], color=MUTED, lw=2, label="chance (random ranking)"),
    ]
    ax.legend(handles=legend, loc="lower left", bbox_to_anchor=(0, 1.01), ncol=3, frameon=False,
              fontsize=9, labelcolor=INK)  # fmt: skip
    fig.tight_layout()
    out = ROOT / "docs/img/matrix-s22.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=SURFACE)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
