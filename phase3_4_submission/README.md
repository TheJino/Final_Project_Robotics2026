# CPFA Phases 3–4: experiments, analysis and query cost

Comparison of the teammate's Phase 1–2 CPFA extension (adaptive quadtree of visited locations, guided travel to the least-visited region, 60 s reservations) against the teammate's own baseline CPFA, in ARGoS 3.0.0-beta59 (10×10 m, 24 robots, 256 resources, 12 min, 50 paired seeds × Random / Power-law / Clustered), plus a server query-cost microbenchmark (quadtree vs. linear scan vs. fixed grid).

**Start with [`REPORT.md`](REPORT.md)** (also `REPORT.pdf`). Headline: no significant overall gain (Random +0.2%, Power-law +6.4% with p = 0.071, Clustered −8.1% with p = 0.0028). The quadtree query is ~200× cheaper than scanning 400,000 raw points but is a full traversal of a depth-5 tree, not O(log n), and is not faster than a 32×32 grid at 10×10 m.

## Folder map

```
README.md  REPORT.md  REPORT.pdf  requirements.txt  .gitignore
code/
  teammate_baseline/     buildable CPFA tree: the teammate's baseline (+ CPFA_RESULT line)
  teammate_phase12/      buildable CPFA tree: teammate's quadtree version (+ CPFA_RESULT line)
  patches/               01 upstream->beta59 compat, 02 baseline->quadtree algorithm diff, 03 lineage diff
  harness/               run_experiments.py, analyze.py, templates-teammate/, templates-upstream-reference/
  analysis/              compare_tm.py, query_cost_aggregate.py, extract_quadtree_log_stats.py, exploratory.py
  query_cost/            query_cost.cpp + Makefile (uses ../teammate_phase12/source/Base/QuadTree.cpp unmodified)
  scripts/               build_all.sh, run_comparison.sh, run_query_cost.sh
  PROVENANCE.md          where each piece came from
results/                 tm_baseline.csv, tm_phase12.csv, tm_comparison_summary.csv, query_cost*.csv, ...
figures/                 tm_comparison_boxplot.png, query_cost.png
docs/                    QUERY_COST.md (method notes for the microbenchmark)
```

Files in `results/` starting with `reference_` are context only: `reference_upstream_cpfa_baseline_NOT_COMPARABLE.csv` is the stock upstream CPFA (a different code lineage and configuration, **not** comparable to the algorithm results), and the `reference_teammate_mac_*` files are the teammate's own Mac runs.

## Requirements

Linux with ARGoS 3.0.0-beta59 installed under `/usr/local` (headless is enough), CMake ≥ 3.8, GCC with C++17 (tested: GCC 13.3), Python 3.12. No sudo is needed beyond the ARGoS install itself.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Reproduce

All commands run from this directory.

```bash
# 1. Build both CPFA variants against the installed ARGoS (about 30 s)
code/scripts/build_all.sh

# 2. Run the paired comparison: 2 variants x 3 distributions x seeds 1-50 (300 trials, ~22 min on 8 threads)
#    Resumable. Quick check first:  code/scripts/run_comparison.sh 1-2     (writes into results/tm_*.csv,
#    so use a scratch copy of the repo if you want to keep the published CSVs untouched)
code/scripts/run_comparison.sh 1-50 6

# 3. Statistics and box plot -> results/tm_comparison_summary.csv, figures/tm_comparison_boxplot.png
python code/analysis/compare_tm.py

# 4. Optional: per-run quadtree activity from the raw logs, then the exploratory checks quoted in the report
python code/analysis/extract_quadtree_log_stats.py --logs logs
python code/analysis/exploratory.py

# 5. Query-cost microbenchmark: build, run 5 times (pinned to one core if taskset exists), aggregate
#    -> results/query_cost_raw.csv, results/query_cost.csv, figures/query_cost.png  (~1 min)
code/scripts/run_query_cost.sh
```

Notes:

* Each ARGoS trial takes about 25 s with 6 parallel workers. Per-seed scores are deterministic on a given machine and build, but they differ from the teammate's Mac runs (see the report).
* The experiment XML for the teammate's configuration uses `NestRadius="0.137165501235"`; the teammate's code scales it by √log₂(arena width) to the effective 0.25 m. Do not put 0.25 in these templates.
* `results/tm_comparison_summary.csv` keeps the original statistics columns and adds a 95% bootstrap interval of the mean paired difference (seeded, so it is reproducible).
* To rebuild `REPORT.pdf` from `REPORT.md`: `python code/scripts/render_report_pdf.py` (needs the `markdown` package from `requirements.txt` and Google Chrome or Chromium on the PATH; no other tools).
