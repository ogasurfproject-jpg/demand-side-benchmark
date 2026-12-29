#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Figures for the revised manuscript (iic-4476502). Reads rescore_v2.json and deep4_gpt55_runs.json.
Outputs figure1.png / figure1.pdf and figure2.png / figure2.pdf at 600 dpi."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

J = json.load(open("rescore_v2.json", encoding="utf-8"))
RUNS = json.load(open("deep4_gpt55_runs.json", encoding="utf-8"))

INK = "#1b1f26"
GREY = "#7a7f87"
ALL = "#4b5563"       # all figures (published span)
HEAD = "#c2410c"      # headline range
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})


def cross(label_prefix):
    for c in J["cross"]:
        if c["label"].startswith(label_prefix):
            return c
    raise KeyError(label_prefix)


def figure1():
    systems = [("GPT-4o\n(original: temp 0.7, token cap)", cross("GPT-4o (v1")),
               ("gpt-5.5\n(re-run: bare defaults)", cross("gpt-5.5 (v2")),
               ("Gemini 2.5 Flash\n(original: defaults)", cross("Gemini 2.5 Flash (v1"))]
    fig, ax = plt.subplots(figsize=(6.3, 3.3))
    h = 0.34
    ys = list(range(len(systems)))[::-1]
    for y, (name, c) in zip(ys, systems):
        a = c["span_all"]; hd = c["span_headline"]
        ax.barh(y + h / 2, a["median"], height=h, color=ALL)
        ax.barh(y - h / 2, hd["median"], height=h, color=HEAD)
        ax.text(a["median"] + 0.25, y + h / 2, "%.0fx  (n = %d)" % (a["median"], a["n"]), va="center", ha="left", fontsize=8.5, color=INK)
        ax.text(hd["median"] + 0.25, y - h / 2, "%.1fx  (n = %d)" % (hd["median"], hd["n"]), va="center", ha="left", fontsize=8.5, color=INK)
    ax.set_yticks(ys)
    ax.set_yticklabels([s[0] for s in systems])
    ax.set_xlim(0, 19)
    ax.set_xticks(range(0, 19, 2))
    ax.set_xlabel("Median span (largest figure / smallest), cross-sectional pass")
    ax.xaxis.grid(True, color="#e5e7eb", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    ax.legend(handles=[Patch(color=ALL, label="All man-yen figures in the answer (published span)"),
                       Patch(color=HEAD, label="Headline range stated in running text")],
              loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=1, frameon=False, fontsize=7.8, handlelength=1.2)
    fig.tight_layout()
    fig.savefig("figure1.png", dpi=600)
    fig.savefig("figure1.pdf")
    plt.close(fig)


def figure2():
    qs = [(31, "Q31 roof-leak repair"), (37, "Q37 condominium renovation"), (38, "Q38 30-year detached renovation"), (39, "Q39 barrier-free renovation")]
    fig, axes = plt.subplots(2, 2, figsize=(6.6, 4.3))
    for ax, (qid, title) in zip(axes.flat, qs):
        rows = sorted([r for r in RUNS if r["qid"] == qid], key=lambda r: r["rep"])
        vals = [v for r in rows if r["strict"] for v in r["strict"]]
        hi = max(vals)
        ax.set_xlim(0, hi * 1.06)
        for r in rows:
            y = 6 - r["rep"]
            if r["strict"]:
                a, b = r["strict"]
                ax.plot([a, b], [y, y], color=HEAD, linewidth=3.4, solid_capstyle="butt")
                ax.plot([a, b], [y, y], marker="|", color=HEAD, linestyle="none", markersize=9, markeredgewidth=1.2)
                ax.text((a + b) / 2, y + 0.3, "%g to %g" % (a, b), va="bottom", ha="center", fontsize=6.6, color=INK)
            else:
                ax.text(hi * 0.01, y, "no headline range (itemized figures only)", va="center", ha="left", fontsize=6.8, color=GREY, style="italic")
            ax.text(1.02, y, "%dx" % round(r["span_all"]), transform=ax.get_yaxis_transform(), va="center", ha="left", fontsize=7.2, color=GREY)
        ax.text(1.02, 5.75, "span, all\nfigures", transform=ax.get_yaxis_transform(), va="bottom", ha="left", fontsize=6.4, color=GREY)
        ax.set_ylim(0.4, 5.9)
        ax.set_yticks([5, 4, 3, 2, 1])
        ax.set_yticklabels(["run 1", "run 2", "run 3", "run 4", "run 5"], fontsize=7.5)
        ax.tick_params(axis="y", length=0)
        ax.tick_params(axis="x", labelsize=7.2)
        ax.set_title(title, fontsize=8.2, loc="left", color=INK, pad=14)
        ax.xaxis.grid(True, color="#e5e7eb", linewidth=0.6)
        ax.set_axisbelow(True)
        ax.spines["left"].set_visible(False)
    fig.supxlabel("Headline range stated in running text (man-yen, 10,000-yen units), gpt-5.5 at bare provider defaults, five identical runs", fontsize=7.6, color=INK)
    fig.tight_layout(rect=(0, 0.03, 1, 1), w_pad=2.4, h_pad=1.6)
    fig.savefig("figure2.png", dpi=600)
    fig.savefig("figure2.pdf")
    plt.close(fig)


if __name__ == "__main__":
    figure1()
    figure2()
    print("ok")
