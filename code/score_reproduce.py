#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
score_reproduce.py - Reproduce the reported figures from the released raw outputs.
Self-contained: standard library only. No network, no API keys, no external modules.

Inputs (same folder):
  benchmark_results_anonymized.csv  - cross-sectional pass, 40 questions, one run each
  repeat_trials_anonymized.csv      - repeated runs (5x) of four questions, two models

Cross-sectional: recomputes price-range width per model (max man-yen / min man-yen,
  1 dp; <2 figures -> 1.0); reports median, maximum and the over-charge marker count.
Repeated runs: recomputes the sample standard deviation of the width per model per
  question over the valid runs.
Run: python3 score_reproduce.py
"""
import csv, re, statistics, os

HERE = os.path.dirname(os.path.abspath(__file__))
CROSS = os.path.join(HERE, "benchmark_results_anonymized.csv")
REPEAT = os.path.join(HERE, "repeat_trials_anonymized.csv")
REPEAT20 = os.path.join(HERE, "repeat20_anonymized.csv")

def width_ratio(text):
    vals = []
    for m in re.finditer(r'([0-9,]+(?:\.[0-9]+)?)\s*万円', text or ""):
        try:
            v = float(m.group(1).replace(',', ''))
            if v > 0: vals.append(v)
        except ValueError:
            pass
    return round(max(vals)/min(vals), 1) if len(vals) >= 2 else None  # <2 figures = not scorable

def cross_sectional():
    rows = list(csv.DictReader(open(CROSS, encoding="utf-8-sig")))
    print(f"[cross-sectional] {len(rows)} questions\n")
    for label, col in [("GPT-4o", "chatgpt_full"), ("Gemini 2.5 Flash", "gemini_full")]:
        ws = [(width_ratio(r.get(col)), r.get("no"), r.get("question_en","")) for r in rows]
        scored = [(w,no,q) for (w,no,q) in ws if w is not None]
        nums = [w for w,_,_ in scored]
        mx = max(scored, key=lambda x: x[0])
        q = statistics.quantiles(nums, n=4)
        print(f"  {label}: scored {len(nums)}/{len(rows)} questions; "
              f"median width = {statistics.median(nums)} (Q1 {round(q[0],1)}, Q3 {round(q[2],1)}); "
              f"max = {mx[0]} (no={mx[1]}: {mx[2]})")
        print(f"    not scorable (no computable range): {len(rows)-len(nums)} questions [excluded, not counted as width 1.0]")
    print("\n  over-charge ceiling marker:")
    for label, col in [("structured engine","engine_clean"),("GPT-4o","chatgpt_full"),("Gemini 2.5 Flash","gemini_full")]:
        n = sum(1 for r in rows if "\u26a0" in (r.get(col) or ""))
        nos = [r.get("no") for r in rows if "\u26a0" in (r.get(col) or "")]
        extra = f" (questions {', '.join(nos)})" if nos else ""
        print(f"    {label}: {n} of {len(rows)}{extra}")

def repeated():
    if not os.path.exists(REPEAT):
        print("\n[repeated] repeat_trials_anonymized.csv not found - skipping.")
        return
    rows = list(csv.DictReader(open(REPEAT, encoding="utf-8-sig")))
    print(f"\n[repeated] {len(rows)} rows; sample standard deviation of width per model/question:")
    models = sorted(set(r["model"] for r in rows))
    qs = sorted(set(r["no"] for r in rows), key=lambda x:int(x))
    for model in models:
        print(f"  {model}:")
        for no in qs:
            vals = [float(r["width"]) for r in rows
                    if r["no"]==no and r["model"]==model and r["valid"]=="Y"]
            if not vals: continue
            sd = round(statistics.stdev(vals),2) if len(vals)>1 else 0
            print(f"    Q{no}: n={len(vals)} median={round(statistics.median(vals),1)} "
                  f"sample SD={sd}")

def distribution_by_category():
    """R1b: width distribution and per-category medians, scored questions only."""
    rows = list(csv.DictReader(open(CROSS, encoding="utf-8-sig")))
    print("\n[distribution] width spread and category medians (scored questions only):")
    cats = [("Exterior",1,8),("Water-related fixtures/equipment",9,16),("Interior",17,22),
            ("Electrical/heating",23,28),("Maintenance/demolition/grounds",29,35),("Large-scale",36,40)]
    for label, col in [("GPT-4o","chatgpt_full"),("Gemini 2.5 Flash","gemini_full")]:
        vals = [w for w in (width_ratio(r.get(col)) for r in rows) if w is not None]
        print(f"  {label}: >2x={sum(v>2 for v in vals)} >10x={sum(v>10 for v in vals)} "
              f">50x={sum(v>50 for v in vals)} of {len(vals)} scored")
        for nm,a,b in cats:
            cv = [w for w in (width_ratio(r.get(col)) for r in rows if a<=int(r["no"])<=b) if w is not None]
            med = round(statistics.median(cv),1) if cv else None
            print(f"      {nm}: median={med} (scored {len(cv)})")

def repeated_broad():
    """R3b: sample SD per model/question over 20 questions.
    Uses the width/valid columns (scored at collection time on the complete answer);
    the 'full' column is truncated to 1500 chars for size and is for inspection only."""
    if not os.path.exists(REPEAT20):
        print("\n[repeated-20] repeat20_anonymized.csv not found - skipping.")
        return
    rows = list(csv.DictReader(open(REPEAT20, encoding="utf-8-sig")))
    print(f"\n[repeated-20] {len(rows)} rows; sample SD of width per model/question:")
    models = ["GPT-4o","Gemini 2.5 Flash"]
    qs = sorted(set(r["no"] for r in rows), key=lambda x:int(x))
    for model in models:
        scored=0
        print(f"  {model}:")
        for no in qs:
            vals = [float(r["width"]) for r in rows
                    if r["no"]==no and r["model"]==model and r["valid"]=="Y"]
            if len(vals) >= 2:
                scored += 1
                print(f"    Q{no}: n={len(vals)} median={round(statistics.median(vals),1)} "
                      f"sample SD={round(statistics.stdev(vals),2)}")
            else:
                print(f"    Q{no}: not scorable (n_valid={len(vals)})")
        print(f"    questions with a computable SD: {scored}/{len(qs)}")

if __name__ == "__main__":
    cross_sectional()
    distribution_by_category()
    repeated()
    repeated_broad()
