# A Demand-Side Benchmark for Consumer-Facing Construction Cost Questions: the computations of the paper

Code and data for

> Toshikatsu Oga, *A Demand-Side Benchmark for Consumer-Facing Construction Cost Questions: Price-Figure Span, Output Consistency, and the Case for a Verifiable Reference Layer*, Intelligent Infrastructure and Construction 2026, 2(4), 15, <https://doi.org/10.3390/iic2040015>, open access, CC BY 4.0.

Forty questions that a homeowner in Japan asks about the price of a renovation were put to three language models, some of them five times. The paper measures how far apart the prices inside one answer lie, and how far the answers to the same question differ. This directory holds the answers as they came, the scorer and one command, so that somebody else can see whether the tables follow from the answers.

## Run it

You need Python 3.8 or later. Nothing is fetched, no key is needed, and no model is called. The tables take about a second and 20 MB of memory, the figures a few seconds and 160 MB. The answers are in Japanese, but you need no Japanese: the scorer looks for the numbers in front of 万円 (ten thousand yen).

    python3 run.py

or `make`. It should end with

    table1.csv is the paper's table
    table2.csv is the paper's table
    table3.csv is the paper's table
    table4.csv is the paper's table
    table5.csv is the paper's table

The exit code is 0 only then. If matplotlib is installed, Figures 1 and 2 are drawn as well (`pip install matplotlib`; the paper used 3.10.9). `output/` is made new on every run.

## What goes in

| Path | What it is |
|---|---|
| `data/benchmark_results_anonymized-4.csv` | Forty questions, one answer each from GPT-4o and Gemini 2.5 Flash, with the full text of every answer |
| `data/repeat_trials_anonymized.csv` | Four questions, five answers each, same two models |
| `data/repeat20_anonymized.csv` | Twenty questions, five answers each, same two models. The text is cut at 1,500 characters; the `width` column was computed on the whole answer when it was collected |
| `data/runs.zip` | The later run with GPT-5.5 at the provider's defaults: `run_a` 40 questions once, `run_b` 20 questions five times, `run_c` 4 questions five times. `raw.jsonl` has every call |
| `data/deep4_gpt55_runs.json` | Input of Figure 2, made by the scorer's functions |
| `code/rescore_v2.py` | The scorer behind Tables 1 to 5. Its rules are in words in its comments |
| `code/make_figures.py` | Draws Figures 1 and 2 |
| `code/bench_rerun_matched_v1.py` | How the later answers were collected. Not run here: it needs a key and costs money |
| `code/score_reproduce.py`, `code/rerun_scoring_v1.py` | The older scorers, for the span only. Not needed for the tables |
| `expected/` | Tables 1 to 5, copied by hand from the published page, not from a run |

These files are the ones of the Zenodo record [10.5281/zenodo.22970473](https://doi.org/10.5281/zenodo.22970473) (version 3), unchanged. `run.py` compares their MD5 with the ones Zenodo shows (`data/ZENODO_MD5`) before it does anything else.

## What comes out

| Path | Where it is in the paper |
|---|---|
| `output/table1.csv` | Table 1: full span and headline range, 40 questions, one answer per model |
| `output/table2.csv` | Table 2: which kinds of figures make up the span |
| `output/table3.csv` | Table 3: how the spans are distributed |
| `output/table4.csv` | Table 4: four questions, five answers each |
| `output/table5.csv` | Table 5: twenty questions, five answers each |
| `output/figure1.png`, `output/figure2.png` | Figures 1 and 2, if matplotlib is installed. The journal's version writes the multiplication sign where these write the letter x |
| `output/scorer_log.txt`, `output/work/` | What the scorer printed, and its own result files |

## What this shows, and what it does not

- A match shows that the five tables follow from the stored answers by the stated rules. It does not show that a model would answer the same today. The models have changed, and some are gone.
- It does not show that any price in an answer is right. The paper does not claim that either.
- What counts as a unit rate, an itemized line or a headline range is decided by patterns in `code/rescore_v2.py`. They are rules of thumb. Somebody who draws the line elsewhere gets other numbers, and can: the texts are all here.
- The answers were collected by the author, who also runs a service that offers price references. The paper says so.

## A fault in the record, found while this was made

In the Zenodo record the scripts look for their input files under other names than the record gives them, so they stop with "No such file" until somebody renames the files. The numbers are not affected. `run.py` puts copies under the names that the scorer expects, and leaves the published files as they are.

## Licences

`run.py`: MIT (`LICENSE`). Everything in `data/`, `code/` and `expected/`: CC BY 4.0, as in the Zenodo record.
