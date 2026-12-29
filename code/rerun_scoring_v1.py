#!/usr/bin/env python3
# rerun_scoring_v1.py - Score matched-rerun outputs with the SAME metric
# implementation as the official score_reproduce.py, and print table-ready
# numbers for the revision (Tables 2/3/4/5/6).
#
# Input: one or more run directories, each containing responses.csv with
#        columns: qid,question,model,rep,response
#        (as produced by bench_rerun_matched_v1.py)
# Usage: python3 rerun_scoring_v1.py run_a run_b run_c
#
# Validation mode (sandbox): --selftest <zenodo_dir> converts the official
# anonymized CSVs into responses.csv shape and must reproduce the paper's
# published numbers exactly.

import csv
import os
import re
import statistics
import sys

MARKER = "⚠"  # over-charge ceiling marker

CATS = [
    ("Exterior", 1, 8),
    ("Water-related fixtures/equipment", 9, 16),
    ("Interior", 17, 22),
    ("Electrical/heating", 23, 28),
    ("Maintenance/demolition/grounds", 29, 35),
    ("Large-scale", 36, 40),
]


def width_ratio(text):
    # identical logic to score_reproduce.py
    vals = []
    for m in re.finditer(r'([0-9,]+(?:\.[0-9]+)?)\s*万円', text or ""):
        try:
            v = float(m.group(1).replace(',', ''))
            if v > 0:
                vals.append(v)
        except ValueError:
            pass
    return round(max(vals) / min(vals), 1) if len(vals) >= 2 else None


def load_rows(rundir):
    path = os.path.join(rundir, "responses.csv")
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def cross_tables(rows):
    models = sorted(set(r["model"] for r in rows))
    print("== cross-sectional (Table 2 / 3 / 4 cells) ==")
    for model in models:
        mr = [r for r in rows if r["model"] == model]
        ws = [(width_ratio(r["response"]), r["qid"]) for r in mr]
        scored = [(w, q) for (w, q) in ws if w is not None]
        nums = [w for w, _ in scored]
        n = len(mr)
        if not nums:
            print("  %s: no scorable answers (n=%d)" % (model, n))
            continue
        mx = max(scored, key=lambda x: x[0])
        med = statistics.median(nums)
        if len(nums) >= 4:
            q = statistics.quantiles(nums, n=4)
            q1, q3 = round(q[0], 1), round(q[2], 1)
        else:
            q1 = q3 = None
        print("  %s: scored %d/%d; median=%s Q1=%s Q3=%s; max=%s (qid=%s); not_scorable=%d"
              % (model, len(nums), n, med, q1, q3, mx[0], mx[1], n - len(nums)))
        print("    dist: >2x=%d >10x=%d >50x=%d of %d"
              % (sum(v > 2 for v in nums), sum(v > 10 for v in nums),
                 sum(v > 50 for v in nums), len(nums)))
        for nm, a, b in CATS:
            cv = [w for (w, q2) in scored if a <= int(q2) <= b]
            print("      %s: median=%s (scored %d)"
                  % (nm, round(statistics.median(cv), 1) if cv else None, len(cv)))
        nmk = sum(1 for r in mr if MARKER in (r["response"] or ""))
        print("    ceiling marker: %d of %d" % (nmk, n))


def repeat_tables(rows, label):
    models = sorted(set(r["model"] for r in rows))
    qs = sorted(set(r["qid"] for r in rows), key=lambda x: int(re.sub(r'\D', '', x) or 0))
    print("== %s (SD of width over valid reps) ==" % label)
    for model in models:
        print("  %s:" % model)
        computable = 0
        for qid in qs:
            vals = [width_ratio(r["response"]) for r in rows
                    if r["qid"] == qid and r["model"] == model]
            vals = [v for v in vals if v is not None]
            if len(vals) >= 2:
                computable += 1
                print("    Q%s: n=%d median=%s SD=%s"
                      % (qid, len(vals), round(statistics.median(vals), 1),
                         round(statistics.stdev(vals), 2)))
            else:
                print("    Q%s: not scorable (n_valid=%d)" % (qid, len(vals)))
        print("    questions with computable SD: %d/%d" % (computable, len(qs)))


def selftest(zdir):
    # cross: map chatgpt_full/gemini_full/engine_clean into responses shape
    cross = list(csv.DictReader(open(os.path.join(zdir, "benchmark_results_anonymized.csv"),
                                     encoding="utf-8-sig")))
    rows = []
    for r in cross:
        rows.append({"qid": r["no"], "model": "GPT-4o", "response": r.get("chatgpt_full", "")})
        rows.append({"qid": r["no"], "model": "Gemini 2.5 Flash", "response": r.get("gemini_full", "")})
        rows.append({"qid": r["no"], "model": "structured engine", "response": r.get("engine_clean", "")})
    cross_tables(rows)
    rep = list(csv.DictReader(open(os.path.join(zdir, "repeat_trials_anonymized.csv"),
                                   encoding="utf-8-sig")))
    rrows = [{"qid": r["no"], "model": r["model"], "response": r.get("answer_full", "")}
             for r in rep]
    repeat_tables(rrows, "deep repeat (from answer_full)")
    print("NOTE: official deep-repeat SDs use the released width/valid columns;")
    print("      recomputing from answer_full must agree where answers are complete.")


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit("usage: rerun_scoring_v1.py <run_dir> [...] | --selftest <zenodo_dir>")
    if args[0] == "--selftest":
        selftest(args[1])
        return
    for d in args:
        rows = load_rows(d)
        reps = set(r["rep"] for r in rows)
        print("\n#### %s (rows=%d, reps=%s) ####" % (d, len(rows), sorted(reps)))
        if len(reps) <= 1:
            cross_tables(rows)
        else:
            repeat_tables(rows, d)


if __name__ == "__main__":
    main()
