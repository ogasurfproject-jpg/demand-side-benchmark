#!/usr/bin/env python3
"""Recompute Tables 1 to 5 (and Figures 1 and 2) of the paper from the raw model outputs, and compare them with the
tables as printed.

    python3 run.py

Python 3.8 or later, standard library only. No network, no key, no model is called. A few seconds.
The figures are drawn too if matplotlib is installed; without it they are left out and the run still counts.

The scorer is code/rescore_v2.py, the file of the Zenodo record, unchanged. It expects its input under other names than
the record gives them, so this script puts copies under those names into output/work/ and runs it there.

Exit code 0: every table is the printed one. 1: a difference, or a file that is not the one of the Zenodo record.
"""
import csv
import hashlib
import importlib.util
import io
import json
import os
import shutil
import statistics
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
WORK = os.path.join(OUT, "work")
WARNING_SIGN = "\u26a0"          # the mark that stands for "above this price, ask": Table 1, last column

GPT4O, GPT55, GEMINI = "GPT-4o (v1, T=0.7, 1200 tok)", "gpt-5.5 (v2 rerun, defaults)", "Gemini 2.5 Flash (v1)"
CROSS = [("GPT-4o", "original", "temp 0.7, cap", GPT4O), ("GPT-5.5", "re-run", "bare defaults", GPT55),
         ("Gemini 2.5 Flash", "original", "defaults", GEMINI)]
DEEP = ["deep4 GPT-4o (v1)", "deep4 Gemini 2.5 Flash (v1)", "deep4 gpt-5.5 (v2 rerun, defaults)"]
BROAD = ["repeat20 GPT-4o (v1, full truncated 1500)", "repeat20 Gemini 2.5 Flash (v1, full truncated 1500)",
         "repeat20 gpt-5.5 (v2 rerun, defaults)"]
QUESTIONS = [("31", "roof-leak repair"), ("37", "condominium renovation"), ("38", "30-yr detached renovation"),
             ("39", "barrier-free renovation")]


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def same_as_zenodo():
    bad = []
    with open(os.path.join(HERE, "data", "ZENODO_MD5"), encoding="utf-8") as f:
        for line in f:
            want, name = line.split()
            if md5(os.path.join(HERE, *name.split("/"))) != want:
                bad.append(name)
    return bad


def lay_out():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(WORK)
    data = os.path.join(HERE, "data")
    for name in ("benchmark_results_anonymized-4.csv", "repeat_trials_anonymized.csv", "repeat20_anonymized.csv"):
        shutil.copyfile(os.path.join(data, name), os.path.join(WORK, "zenodo_" + name))
    with zipfile.ZipFile(os.path.join(data, "runs.zip")) as z:
        z.extractall(os.path.join(WORK, "runs"))
    for name in ("rescore_v2.py", "make_figures.py"):
        shutil.copyfile(os.path.join(HERE, "code", name), os.path.join(WORK, name))


def text(rows):
    f = io.StringIO()
    csv.writer(f, lineterminator="\n").writerows(rows)
    return f.getvalue()


def one(v):                    # as the paper prints a span: one decimal below 100, and above it only if there is one
    return "%.1f" % v if v < 100 else "%g" % round(v, 1)


def two(v):                    # as the paper prints a ratio: up to two decimals, at least one
    return str(float(round(v, 2)))


def tables(scorer, cross, repeat, threshold):
    t1 = [["System (Settings)", "Scored", "Full Span, Median", "Q1/Q3", "Max (Qid)", "Headline, Median (n)", "Threshold"]]
    t2 = [["System", "Figures (Total)", "On Itemized Lines", "Unit Rates", "Full Span", "Excluding Unit Rates",
           "Prose Figures Only (n)"]]
    t3 = [["System, Quantity", ">2x", ">10x", ">50x", "Scored n"]]
    for name, kind, settings, label in CROSS:
        s = cross[label]
        full, head, prose = s["span_all"], s["span_headline"], s["span_prose"]
        top = max((r for r in s["rows"] if r["span_all"]), key=lambda r: r["span_all"])
        t1.append(["%s, %s (%s)" % (name, kind, settings), "%d/%d" % (full["n"], s["n"]), "%.1f" % full["median"],
                   "%.1f/%.1f" % (full["q1"], full["q3"]), "%g (Q%s)" % (top["span_all"], top["qid"]),
                   "%.1f (%d)" % (head["median"], head["n"]), "%d/%d" % (threshold[label], s["n"])])
        total = s["figures_total"]
        t2.append(["%s (%s)" % (name, kind), str(total)]
                  + ["%d (%.0f%%)" % (s[k], 100.0 * s[k] / total) for k in ("figures_itemized", "figures_unit")]
                  + ["%.1f" % full["median"], "%.1f" % s["span_ex_unit"]["median"], "%.1f (%d)" % (prose["median"], prose["n"])])
        for what, q in (("full span", full), ("headline range", head)):
            t3.append(["%s (%s), %s" % (name, kind, what)] + [str(q[k]) for k in ("gt2", "gt10", "gt50", "n")])

    t4 = [["Question", "GPT-4o (Orig)", "Gemini 2.5 (Orig)", "GPT-5.5 (Re-Run)", "GPT-5.5 Headline, Lower/Upper (Runs)"]]
    for qid, name in QUESTIONS:
        line = ["Q%s %s" % (qid, name)]
        for label in DEEP:
            v = [r for r in repeat[label]["rows"] if r["qid"] == qid][0]["span_all_values"]
            line.append("%.1f/%.1f (%s to %s)" % (statistics.median(v), statistics.stdev(v), one(min(v)), one(max(v))))
        r = [r for r in repeat[DEEP[2]]["rows"] if r["qid"] == qid][0]
        line.append("%.1f/%.1f (%d)" % (r["lo_ratio"], r["hi_ratio"], r["n_headline"]) if r["n_headline"] >= 2
                    else "single run (%d)" % r["n_headline"])
        t4.append(line)

    b = [repeat[k] for k in BROAD]
    n = [s["questions"] for s in b]
    sds = [[r["span_all_sd"] for r in s["rows"] if r["span_all_sd"] is not None] for s in b]

    def sd(v):
        return "%.2f" % v if 0 < v < 1 else "%.1f" % v
    t5 = [["", "GPT-4o (Orig)", "Gemini 2.5 (Orig)", "GPT-5.5 (Re-Run)"],
          ["Questions with computable span SD"] + ["%d/%d" % (len(x), k) for x, k in zip(sds, n)],
          ["Questions with span SD above zero"] + ["%d/%d" % (sum(1 for y in x if y > 0), k) for x, k in zip(sds, n)],
          ["Span SD range across questions"] + ["%s to %s" % (sd(min(x)), sd(max(x))) for x in sds],
          ["Questions with a headline range in 2+ runs"] + ["%d/%d" % (s["questions_with_headline_in_2plus_runs"], k) for s, k in zip(b, n)],
          ["Lower endpoint ratio, median"] + [two(s["lo_ratio_median"]) for s in b],
          ["Upper endpoint ratio, median"] + [two(s["hi_ratio_median"]) for s in b],
          ["Overlap of the runs' headline ranges, median"] + [two(s["overlap_median"]) for s in b],
          ["Questions where all runs share a common price"] + [str(s["questions_all_runs_share_a_common_price"]) for s in b],
          ["Questions with both endpoints within 1.5x"] + [str(s["questions_lo_and_hi_within_1_5x"]) for s in b]]
    return {"table1.csv": t1, "table2.csv": t2, "table3.csv": t3, "table4.csv": t4, "table5.csv": t5}


def main():
    bad = same_as_zenodo()
    if bad:
        print("not the file of the Zenodo record: " + ", ".join(bad))
        return 1
    print("data and code: the 10 files are those of the Zenodo record (doi:10.5281/zenodo.22970473)")
    lay_out()
    p = subprocess.run([sys.executable, "-X", "utf8", "rescore_v2.py"], cwd=WORK, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    with open(os.path.join(OUT, "scorer_log.txt"), "wb") as f:
        f.write(p.stdout.replace(b"\r\n", b"\n"))
    first = p.stdout.decode("utf-8", "replace").splitlines()[:1]
    if p.returncode or first != ["validation of span_all against the published width columns: identical"]:
        print("the scorer stopped or its own check failed, see output/scorer_log.txt")
        return 1
    print("scorer: ran; it reproduces the span column that was written when the answers were collected")

    spec = importlib.util.spec_from_file_location("rescore_v2", os.path.join(WORK, "rescore_v2.py"))
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    with open(os.path.join(WORK, "rescore_v2.json"), encoding="utf-8") as f:
        result = json.load(f)
    cross = {s["label"]: s for s in result["cross"]}
    repeat = {s["label"]: s for s in result["repeat"]}
    answers = scorer.load()["cross"]
    threshold = {k: sum(1 for t in answers[k].values() if WARNING_SIGN in (t or "")) for k in (GPT4O, GPT55, GEMINI)}

    failed = 0
    for name, rows in sorted(tables(scorer, cross, repeat, threshold).items()):
        got = text(rows)
        with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as f:
            f.write(got)
        with open(os.path.join(HERE, "expected", name), encoding="utf-8", newline="") as f:
            want = f.read()
        if got == want:
            print("%s is the paper's table" % name)
        else:
            failed += 1
            print("%s DIFFERS from the paper's table" % name)
            for a, b in zip(want.splitlines(), got.splitlines()):
                if a != b:
                    print("  paper: " + a + "\n  here:  " + b)

    try:
        import matplotlib  # noqa: F401
    except ImportError:
        print("figures: matplotlib is not installed, so Figures 1 and 2 are not drawn (pip install matplotlib)")
    else:
        shutil.copyfile(os.path.join(HERE, "data", "deep4_gpt55_runs.json"), os.path.join(WORK, "deep4_gpt55_runs.json"))
        p = subprocess.run([sys.executable, "-X", "utf8", "make_figures.py"], cwd=WORK, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if p.returncode:
            failed += 1
            print("figures: make_figures.py stopped:\n" + p.stdout.decode("utf-8", "replace")[-600:])
        else:
            for name in ("figure1.png", "figure2.png"):
                shutil.copyfile(os.path.join(WORK, name), os.path.join(OUT, name))
            print("figures: drawn, output/figure1.png and output/figure2.png")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
