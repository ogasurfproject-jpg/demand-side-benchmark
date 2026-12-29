#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rescore_v2.py: figure-type-aware re-scoring of the benchmark outputs, for the revision of iic-4476502.

Reviewers 2 and 4 both make the same point: the published span (largest man-yen figure in an answer
divided by the smallest) aggregates headline totals, itemized components and per-unit rates, so a
1,400x span can be a per-square-metre rate sitting next to a project total, not the model being
unstable about one quantity. This script keeps the published metric unchanged (span_all, byte-for-byte
the score_reproduce.py rule) and adds two figure-type-aware readings of the same raw text:

  span_ex_unit   the same rule over man-yen figures that are NOT per-unit rates (a figure followed by
                 a unit marker such as /m2, /坪, /畳, あたり, or preceded by 単価 / あたり)
  span_headline  the first explicit range the answer states ("80万円〜180万円", "500万円から1500万円"),
                 skipping per-unit ranges unless the question itself asks for a unit price (mode=unit);
                 an answer with no explicit range has no headline span (not scorable, same rule as v1)

For repeated runs it adds consistency measures defined on the headline range rather than on the span:
  lo_ratio, hi_ratio   max/min of the lower and of the upper bound across the runs with a headline
  overlap              length of the intersection of all headline ranges over the length of their union
                       (0 when the runs share no common price)

Standard library only. Reads the Zenodo v1 CSVs and the v2 runs/ directories in the working folder.
    python3 rescore_v2.py            # prints the tables and writes rescore_v2.json and rescore_v2.md
"""
import csv, json, os, re, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = re.compile(r'([0-9,]+(?:\.[0-9]+)?)\s*万円')
UNITS = r'(?:㎡|m2|m²|平米|平方メートル|坪|畳|本|枚|台|箇所|か所|ヶ所|カ所|個|セット|ｍ|メートル|kg|㎥|m3|m\b)'
# a per-unit rate: the figure is followed by "/<unit>", "あたり", "につき", "per <unit>", or directly by a unit token
# (with an optional 程度/前後 in between); or preceded, within the same clause, by あたり / 単価 / "1<unit>"
UNIT_AFTER = re.compile(r'^\s*(?:程度|前後|ほど|以内)?\s*(?:(?:/|／|per\s*|毎)\s*' + UNITS + r'|(?:あたり|当たり|につき)|' + UNITS + r')')
UNIT_BEFORE = re.compile(r'(?:あたり|当たり|単価|につき|per\s|1\s*' + UNITS + r')[^0-9。、\n]{0,8}$')
CLAUSE_CUT = re.compile(r'[。\n、；;（(]|\s{2,}')
LINE_BREAK = re.compile(r'\n|\s{2,}')
ITEM_LINE = re.compile(r'^\s*(?:[-*・●○■◆▪▶►■]|\d{1,2}[.)．、]|[①-⑳]|\|)|^[^0-9\n]{1,40}[:：]\s*[0-9約]')
RANGE = re.compile(r'(?:約|およそ)?\s*([0-9,]+(?:\.[0-9]+)?)\s*(?:万円?)?\s*(?:〜|～|~|-|－|ー|―|–|から|乃至)\s*(?:約|およそ)?\s*([0-9,]+(?:\.[0-9]+)?)\s*万円')


def num(s):
    try:
        v = float(s.replace(',', ''))
        return v if v > 0 else None
    except ValueError:
        return None


def figures(text):
    """[(value, start, end, is_unit)] for every man-yen figure, the published rule for value."""
    out = []
    text = text or ""
    for m in FIG.finditer(text):
        v = num(m.group(1))
        if v is None:
            continue
        after = text[m.end():m.end() + 16]
        before = text[max(0, m.start() - 24):m.start()]
        cuts = [c.end() for c in CLAUSE_CUT.finditer(before)]
        if cuts:
            before = before[cuts[-1]:]
        unit = bool(UNIT_AFTER.match(after)) or bool(UNIT_BEFORE.search(before))
        # a "line" ends at a newline or at a run of two or more spaces: the v1 repeat file had its newlines
        # collapsed to double spaces when it was anonymized, and the v2 files keep them
        head = text[max(0, m.start() - 200):m.start()]
        breaks = [b.end() for b in LINE_BREAK.finditer(head)]
        line = head[breaks[-1]:] if breaks else head
        # the head stops at the figure, so a "label: 15万円" line would end at the colon; append the figure's
        # first character so the label form of ITEM_LINE can see the digit (or 約) it requires
        item = bool(ITEM_LINE.match(line + text[m.start():m.start() + 1]))
        out.append((v, m.start(), m.end(), unit, item))
    return out


def span(values):
    return round(max(values) / min(values), 1) if len(values) >= 2 else None


def span_all(text):
    return span([f[0] for f in figures(text)])


def span_ex_unit(text):
    return span([f[0] for f in figures(text) if not f[3]])


def span_prose(text):
    """Figures in running text only: not per-unit and not on an itemized line."""
    return span([f[0] for f in figures(text) if not f[3] and not f[4]])


def headline(text, allow_unit=False, strict=True):
    """(lo, hi) of the first explicit range the answer states, or None.
    strict=True: the range must sit in running text (not on an itemized line); an answer that only itemizes
    states no headline. strict=False: the first non-per-unit range anywhere, itemized or not."""
    text = text or ""
    figs = figures(text)
    by_start = {f[1]: f for f in figs}
    for m in RANGE.finditer(text):
        lo, hi = num(m.group(1)), num(m.group(2))
        if lo is None or hi is None or hi <= lo:
            continue
        f = by_start.get(m.start(2))
        if f is None:
            for g in figs:
                if g[1] <= m.start(2) < g[2]:
                    f = g; break
        if f is None:
            continue
        if strict and f[4]:
            continue                                       # itemized line
        if f[3] and not allow_unit:
            continue                                       # per-unit rate
        return (lo, hi)
    return None


def span_headline(text, allow_unit=False, strict=True):
    h = headline(text, allow_unit, strict)
    return round(h[1] / h[0], 1) if h else None


def q(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return {"n": 0}
    d = {"n": len(vals), "median": round(statistics.median(vals), 1), "max": max(vals)}
    if len(vals) >= 4:
        qq = statistics.quantiles(vals, n=4)
        d["q1"], d["q3"] = round(qq[0], 1), round(qq[2], 1)
    d["gt2"] = sum(v > 2 for v in vals); d["gt10"] = sum(v > 10 for v in vals); d["gt50"] = sum(v > 50 for v in vals)
    return d


def cross_summary(label, answers, modes):
    """answers: {qid: text}. modes: {qid: mode}."""
    rows = []
    for qid, text in answers.items():
        unit_q = modes.get(qid) == "unit"
        figs = figures(text)
        rows.append({"qid": qid, "mode": modes.get(qid), "n_fig": len(figs), "n_unit_fig": sum(1 for f in figs if f[3]),
                     "n_item_fig": sum(1 for f in figs if f[4] and not f[3]),
                     "span_all": span_all(text), "span_ex_unit": span_ex_unit(text), "span_prose": span_prose(text),
                     "span_headline": span_headline(text, allow_unit=unit_q), "headline": headline(text, allow_unit=unit_q),
                     "span_first_range": span_headline(text, allow_unit=unit_q, strict=False)})
    inflated = [r for r in rows if r["span_all"] and r["span_headline"] and r["span_all"] >= 2 * r["span_headline"]]
    return {"label": label, "n": len(rows),
            "span_all": q([r["span_all"] for r in rows]), "span_ex_unit": q([r["span_ex_unit"] for r in rows]),
            "span_prose": q([r["span_prose"] for r in rows]), "span_headline": q([r["span_headline"] for r in rows]),
            "span_first_range": q([r["span_first_range"] for r in rows]),
            "figures_total": sum(r["n_fig"] for r in rows), "figures_unit": sum(r["n_unit_fig"] for r in rows),
            "figures_itemized": sum(r["n_item_fig"] for r in rows),
            "answers_with_unit_rate_figures": sum(1 for r in rows if r["n_unit_fig"]),
            "answers_where_all_span_is_2x_or_more_the_headline_span": len(inflated),
            "rows": rows}


def repeat_summary(label, reps, modes, widths=None):
    """reps: {qid: [text, ...]}. Consistency of the published span (SD) and of the headline range.
    widths: optional {qid: [published width or None, ...]}; when given, the span SD uses these values (scored at
    collection time on the complete answer) instead of recomputing from texts that the release truncated."""
    out = []
    for qid, texts in reps.items():
        unit_q = modes.get(qid) == "unit"
        if widths is not None:
            spans = [w for w in widths.get(qid, []) if w is not None]
        else:
            spans = [s for s in (span_all(t) for t in texts) if s is not None]
        hs = [h for h in (headline(t, allow_unit=unit_q) for t in texts) if h]
        hl = [h for h in (headline(t, allow_unit=unit_q, strict=False) for t in texts) if h]
        row = {"qid": qid, "n_runs": len(texts), "n_span": len(spans),
               "span_all_median": round(statistics.median(spans), 1) if spans else None,
               "span_all_sd": round(statistics.stdev(spans), 2) if len(spans) >= 2 else None,
               "span_all_values": spans, "n_headline": len(hs), "headlines": hs}
        if len(hs) >= 2:
            los, his = [h[0] for h in hs], [h[1] for h in hs]
            inter = min(his) - max(los)
            union = max(his) - min(los)
            row.update({"lo_ratio": round(max(los) / min(los), 2), "hi_ratio": round(max(his) / min(his), 2),
                        "overlap": round(inter / union, 2) if union > 0 and inter > 0 else 0.0,
                        "headline_span_median": round(statistics.median([h[1] / h[0] for h in hs]), 1)})
        if len(hl) >= 2:
            los, his = [h[0] for h in hl], [h[1] for h in hl]
            inter = min(his) - max(los); union = max(his) - min(los)
            row.update({"loose_n": len(hl), "loose_lo_ratio": round(max(los) / min(los), 2), "loose_hi_ratio": round(max(his) / min(his), 2),
                        "loose_overlap": round(inter / union, 2) if union > 0 and inter > 0 else 0.0})
        out.append(row)
    with_h = [r for r in out if r.get("lo_ratio") is not None]
    with_l = [r for r in out if r.get("loose_lo_ratio") is not None]
    return {"label": label, "questions": len(out),
            "questions_with_span_sd": sum(1 for r in out if r["span_all_sd"] is not None),
            "questions_with_headline_in_2plus_runs": len(with_h),
            "lo_ratio_median": round(statistics.median([r["lo_ratio"] for r in with_h]), 2) if with_h else None,
            "hi_ratio_median": round(statistics.median([r["hi_ratio"] for r in with_h]), 2) if with_h else None,
            "overlap_median": round(statistics.median([r["overlap"] for r in with_h]), 2) if with_h else None,
            "questions_all_runs_share_a_common_price": sum(1 for r in with_h if r["overlap"] > 0),
            "questions_lo_and_hi_within_1_5x": sum(1 for r in with_h if r["lo_ratio"] <= 1.5 and r["hi_ratio"] <= 1.5),
            "loose_questions": len(with_l),
            "loose_lo_ratio_median": round(statistics.median([r["loose_lo_ratio"] for r in with_l]), 2) if with_l else None,
            "loose_hi_ratio_median": round(statistics.median([r["loose_hi_ratio"] for r in with_l]), 2) if with_l else None,
            "loose_overlap_median": round(statistics.median([r["loose_overlap"] for r in with_l]), 2) if with_l else None,
            "loose_share_common_price": sum(1 for r in with_l if r["loose_overlap"] > 0),
            "loose_within_1_5x": sum(1 for r in with_l if r["loose_lo_ratio"] <= 1.5 and r["loose_hi_ratio"] <= 1.5),
            "rows": out}


def load():
    cross = list(csv.DictReader(open(os.path.join(HERE, "zenodo_benchmark_results_anonymized-4.csv"), encoding="utf-8-sig")))
    modes = {r["no"]: r["mode"] for r in cross}
    data = {"modes": modes, "cross": {}, "repeat": {}}
    data["cross"]["GPT-4o (v1, T=0.7, 1200 tok)"] = {r["no"]: r["chatgpt_full"] for r in cross}
    data["cross"]["Gemini 2.5 Flash (v1)"] = {r["no"]: r["gemini_full"] for r in cross}
    data["cross"]["structured engine"] = {r["no"]: r["engine_clean"] for r in cross}
    ra = list(csv.DictReader(open(os.path.join(HERE, "runs", "run_a", "responses.csv"), encoding="utf-8-sig")))
    for model in sorted(set(r["model"] for r in ra)):
        data["cross"]["%s (v2 rerun, defaults)" % model] = {r["qid"]: r["response"] for r in ra if r["model"] == model}
    rt = list(csv.DictReader(open(os.path.join(HERE, "zenodo_repeat_trials_anonymized.csv"), encoding="utf-8-sig")))
    for model in sorted(set(r["model"] for r in rt)):
        d = {}
        for r in rt:
            if r["model"] == model:
                d.setdefault(r["no"], []).append(r["answer_full"])
        data["repeat"]["deep4 %s (v1)" % model] = d
    r20 = list(csv.DictReader(open(os.path.join(HERE, "zenodo_repeat20_anonymized.csv"), encoding="utf-8-sig")))
    data["widths"] = {}
    for model in sorted(set(r["model"] for r in r20)):
        d = {}; w = {}
        for r in r20:
            if r["model"] == model:
                d.setdefault(r["no"], []).append(r["full"])
                # the width/valid columns were scored on the complete answer; the released text is truncated to 1,500 chars
                w.setdefault(r["no"], []).append(float(r["width"]) if r["valid"] == "Y" else None)
        label = "repeat20 %s (v1, full truncated 1500)" % model
        data["repeat"][label] = d
        data["widths"][label] = w
    for name, sub in (("run_b", "repeat20"), ("run_c", "deep4")):
        rr = list(csv.DictReader(open(os.path.join(HERE, "runs", name, "responses.csv"), encoding="utf-8-sig")))
        for model in sorted(set(r["model"] for r in rr)):
            d = {}
            for r in rr:
                if r["model"] == model:
                    d.setdefault(r["qid"], []).append(r["response"])
            data["repeat"]["%s %s (v2 rerun, defaults)" % (sub, model)] = d
    return data


def fmt_q(d):
    if not d.get("n"):
        return "n=0"
    return "n=%d median=%s Q1=%s Q3=%s max=%s (>2x %d, >10x %d, >50x %d)" % (
        d["n"], d["median"], d.get("q1"), d.get("q3"), d["max"], d["gt2"], d["gt10"], d["gt50"])


def validate():
    """span_all must equal the width columns the v1 CSVs carry (the published numbers), row by row."""
    cross = list(csv.DictReader(open(os.path.join(HERE, "zenodo_benchmark_results_anonymized-4.csv"), encoding="utf-8-sig")))
    bad = []
    for r in cross:
        for col, txt in (("chatgpt_width", "chatgpt_full"), ("gemini_width", "gemini_full")):
            pub = float(r[col]) if r[col] else None
            got = span_all(r[txt])
            if pub not in (None, 1.0) and got != pub:          # 1.0 with an empty range = not scorable in v1
                bad.append((r["no"], col, pub, got))
    rt = list(csv.DictReader(open(os.path.join(HERE, "zenodo_repeat_trials_anonymized.csv"), encoding="utf-8-sig")))
    for r in rt:
        if r["valid"] == "Y":
            got = span_all(r["answer_full"])
            if got != float(r["width"]):
                bad.append(("deep", r["no"], r["model"], r["trial"], float(r["width"]), got))
    return bad


def main():
    bad = validate()
    print("validation of span_all against the published width columns: %s" % ("identical" if not bad else "MISMATCHES %s" % bad[:10]))
    data = load()
    modes = data["modes"]
    result = {"cross": [], "repeat": []}
    md = ["# rescore_v2: figure-type-aware re-scoring\n",
          "Published metric = span_all (unchanged rule). span_ex_unit drops per-unit rates. span_headline = the first explicit range the answer states.\n",
          "## Cross-sectional (40 questions, one run)\n",
          "| system | span_all (published rule) | span_ex_unit | span_prose (no unit, no itemized) | span_headline (strict: running text) | span_first_range (loose) | figures: total / unit / itemized | all >= 2x headline |",
          "|---|---|---|---|---|---|---|---|"]
    for label, answers in data["cross"].items():
        s = cross_summary(label, answers, modes)
        result["cross"].append(s)
        md.append("| %s | %s | %s | %s | %s | %s | %d / %d / %d | %d |" % (label, fmt_q(s["span_all"]), fmt_q(s["span_ex_unit"]), fmt_q(s["span_prose"]), fmt_q(s["span_headline"]), fmt_q(s["span_first_range"]),
                                                          s["figures_total"], s["figures_unit"], s["figures_itemized"], s["answers_where_all_span_is_2x_or_more_the_headline_span"]))
    md.append("\n## Repeated runs: consistency of the published span vs of the headline range\n")
    md.append("| set | questions | with span SD | strict: with headline in 2+ runs | lo_ratio | hi_ratio | overlap | share a price | within 1.5x | loose: n | lo_ratio | hi_ratio | overlap | share a price | within 1.5x |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for label, reps in data["repeat"].items():
        s = repeat_summary(label, reps, modes, widths=data.get("widths", {}).get(label))
        result["repeat"].append(s)
        md.append("| %s | %d | %d | %d | %s | %s | %s | %d | %d | %d | %s | %s | %s | %d | %d |" % (label, s["questions"], s["questions_with_span_sd"], s["questions_with_headline_in_2plus_runs"],
                                                                 s["lo_ratio_median"], s["hi_ratio_median"], s["overlap_median"],
                                                                 s["questions_all_runs_share_a_common_price"], s["questions_lo_and_hi_within_1_5x"],
                                                                 s["loose_questions"], s["loose_lo_ratio_median"], s["loose_hi_ratio_median"], s["loose_overlap_median"],
                                                                 s["loose_share_common_price"], s["loose_within_1_5x"]))
    md.append("\n## Deep 4 questions, per question\n")
    md.append("| set | Q | span_all values | span SD | headlines (lo, hi) | lo_ratio | hi_ratio | overlap |")
    md.append("|---|---|---|---|---|---|---|---|")
    for s in result["repeat"]:
        if not s["label"].startswith("deep4"):
            continue
        for r in s["rows"]:
            md.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (s["label"], r["qid"], r["span_all_values"], r["span_all_sd"],
                                                                     [(int(a) if a == int(a) else a, int(b) if b == int(b) else b) for a, b in r["headlines"]],
                                                                     r.get("lo_ratio"), r.get("hi_ratio"), r.get("overlap")))
    md.append("\n## Question modes (from the v1 CSV)\n")
    md.append("unit price questions (mode=unit): %s; area-fixed: %s; total: %d" % (
        [k for k, v in modes.items() if v == "unit"], [k for k, v in modes.items() if v == "areafix"], sum(1 for v in modes.values() if v == "total")))
    text = "\n".join(md) + "\n"
    with open(os.path.join(HERE, "rescore_v2.md"), "w", encoding="utf-8") as f:
        f.write(text)
    with open(os.path.join(HERE, "rescore_v2.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print(text)


if __name__ == "__main__":
    main()
