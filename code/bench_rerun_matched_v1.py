#!/usr/bin/env python3
# bench_rerun_matched_v1.py
# HORIZON SHIELD benchmark re-run harness, MATCHED-DEFAULT settings.
#
# Purpose: re-run consumer-facing cost questions against LLM APIs with
#   NO temperature override and NO max-token cap. Both providers are
#   called with bare defaults only (JRT desk-reject prescription #1:
#   "re-run under matched settings").
#
# Pure ASCII source (mojibake-safe). macOS, Python 3.10+.
# Deps: pip install openai google-genai
# Keys: export OPENAI_API_KEY=...   (OpenAI models)
#       export GEMINI_API_KEY=...   (Google models; GOOGLE_API_KEY also OK)
#
# Input : CSV, UTF-8, header row, columns: qid,question
#         (extra columns are ignored; if headers differ, the first two
#          columns are used as qid and question)
# Output: <out>/raw.jsonl      one JSON object per API call (append; safe
#                              to re-run: finished (qid,model,rep) triples
#                              are skipped = resume support)
#         <out>/responses.csv  qid,question,model,rep,response (rebuilt at
#                              the end of every run from raw.jsonl)
#         <out>/meta.json      run metadata (argv, times, versions)
#
# Examples:
#   smoke:  python3 bench_rerun_matched_v1.py --questions questions_40.csv \
#             --models gpt-5.5,gemini-3.5-flash --reps 1 --limit 2 --out smoke
#   run A:  ... --questions questions_40.csv --models gpt-5.5,gemini-3.5-flash \
#             --reps 1 --out run_a
#   run C:  ... --questions questions_20.csv --models gpt-5.5,gemini-3.5-flash \
#             --reps 5 --out run_c --sleep 1
#   pipeline check without keys/network:  add --dry-run

import argparse
import csv
import json
import os
import sys
import time

RETRY_WAITS = [5, 15, 45]  # seconds between retries on API errors


def load_questions(path, limit=0):
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header is None:
            sys.exit("ERROR: questions file is empty: %s" % path)
        cols = [c.strip().lower() for c in header]
        try:
            qi = cols.index("qid")
            ti = cols.index("question")
        except ValueError:
            qi, ti = 0, 1  # fallback: first two columns
            print("NOTE: using first two columns as qid,question")
        for i, r in enumerate(reader):
            if len(r) <= max(qi, ti):
                continue
            qid = (r[qi] or "").strip() or ("q%03d" % (i + 1))
            q = (r[ti] or "").strip()
            if q:
                rows.append((qid, q))
    if limit > 0:
        rows = rows[:limit]
    if not rows:
        sys.exit("ERROR: no questions loaded from %s" % path)
    return rows


def provider_of(model):
    return "google" if model.lower().startswith("gemini") else "openai"


def call_openai(model, question, api_mode):
    from openai import OpenAI
    client = OpenAI()
    if api_mode == "responses":
        r = client.responses.create(model=model, input=question)
        text = r.output_text
        usage = getattr(r, "usage", None)
    else:
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": question}],
        )  # deliberately NO temperature, NO max_tokens
        text = r.choices[0].message.content
        usage = getattr(r, "usage", None)
    u = None
    if usage is not None:
        try:
            u = usage.model_dump()
        except Exception:
            u = str(usage)
    return text, u


def call_google(model, question):
    from google import genai
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    client = genai.Client(api_key=key)
    r = client.models.generate_content(model=model, contents=question)
    # deliberately NO GenerateContentConfig: provider defaults only
    text = r.text
    u = None
    um = getattr(r, "usage_metadata", None)
    if um is not None:
        u = {
            "prompt_tokens": getattr(um, "prompt_token_count", None),
            "output_tokens": getattr(um, "candidates_token_count", None),
            "total_tokens": getattr(um, "total_token_count", None),
        }
    return text, u


def call_model(model, question, api_mode, dry):
    if dry:
        return "DRYRUN response for %s" % model, None
    if provider_of(model) == "google":
        return call_google(model, question)
    return call_openai(model, question, api_mode)


def load_done(raw_path):
    done = set()
    if not os.path.exists(raw_path):
        return done
    with open(raw_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("kind") == "call" and o.get("response") is not None:
                done.add((o.get("qid"), o.get("model"), o.get("rep")))
    return done


def main():
    ap = argparse.ArgumentParser(description="Matched-default LLM re-run harness")
    ap.add_argument("--questions", required=True, help="CSV with qid,question")
    ap.add_argument("--models", required=True,
                    help="comma list, e.g. gpt-5.5,gemini-3.5-flash")
    ap.add_argument("--reps", type=int, default=1, help="repetitions per question")
    ap.add_argument("--limit", type=int, default=0, help="use only first N questions")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--sleep", type=float, default=0.5,
                    help="seconds to wait between calls")
    ap.add_argument("--openai-api", choices=["chat", "responses"], default="chat",
                    help="OpenAI endpoint style (default: chat completions)")
    ap.add_argument("--dry-run", action="store_true",
                    help="no API calls; writes fake responses to test the pipeline")
    args = ap.parse_args()

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    questions = load_questions(args.questions, args.limit)
    os.makedirs(args.out, exist_ok=True)
    raw_path = os.path.join(args.out, "raw.jsonl")
    done = load_done(raw_path)

    total = len(questions) * len(models) * args.reps
    print("questions=%d models=%s reps=%d -> total calls=%d (already done: %d)"
          % (len(questions), ",".join(models), args.reps, total, len(done)))

    meta = {
        "kind": "meta",
        "argv": sys.argv,
        "settings_note": "provider defaults only; no temperature, no max tokens",
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "python": sys.version.split()[0],
    }
    with open(os.path.join(args.out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    ok = fail = skip = 0
    with open(raw_path, "a", encoding="utf-8") as raw:
        for rep in range(1, args.reps + 1):
            for qid, q in questions:
                for model in models:
                    key = (qid, model, rep)
                    if key in done:
                        skip += 1
                        continue
                    rec = {
                        "kind": "call", "ts": time.strftime(
                            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "qid": qid, "model": model, "rep": rep,
                        "provider": provider_of(model), "question": q,
                        "response": None, "usage": None,
                        "latency_s": None, "error": None,
                    }
                    last_err = None
                    for attempt, wait in enumerate([0] + RETRY_WAITS):
                        if wait:
                            time.sleep(wait)
                        t0 = time.time()
                        try:
                            text, usage = call_model(
                                model, q, args.openai_api, args.dry_run)
                            rec["response"] = text
                            rec["usage"] = usage
                            rec["latency_s"] = round(time.time() - t0, 2)
                            last_err = None
                            break
                        except Exception as e:
                            last_err = "%s: %s" % (type(e).__name__, e)
                            print("  retry %s %s rep%d (%s)"
                                  % (qid, model, rep, last_err))
                    if last_err:
                        rec["error"] = last_err
                        fail += 1
                        print("FAIL %s %s rep%d" % (qid, model, rep))
                    else:
                        ok += 1
                        print("ok   %s %s rep%d (%.1fs)"
                              % (qid, model, rep, rec["latency_s"]))
                    raw.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    raw.flush()
                    if not args.dry_run:
                        time.sleep(args.sleep)

    # rebuild responses.csv from raw.jsonl (successful calls only)
    rows = []
    with open(raw_path, encoding="utf-8") as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("kind") == "call" and o.get("response") is not None:
                rows.append(o)
    rows.sort(key=lambda o: (str(o.get("qid")), o.get("model"), o.get("rep")))
    csv_path = os.path.join(args.out, "responses.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["qid", "question", "model", "rep", "response"])
        for o in rows:
            w.writerow([o["qid"], o["question"], o["model"], o["rep"],
                        o["response"]])
    print("done: ok=%d fail=%d skipped=%d" % (ok, fail, skip))
    print("raw:  %s" % raw_path)
    print("csv:  %s (%d rows)" % (csv_path, len(rows)))
    if fail:
        print("NOTE: failures stay resumable - just re-run the same command.")


if __name__ == "__main__":
    main()
