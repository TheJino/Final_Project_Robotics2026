#!/usr/bin/env python3
"""Aggregate results/query_cost_raw.csv (5 runs of query_cost) -> results/query_cost.csv and figures/query_cost.png."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("--results", type=Path, default=ROOT / "results")
ap.add_argument("--outdir", type=Path, default=None)
args = ap.parse_args()
out_res = args.outdir or args.results
out_fig = args.outdir or ROOT / "figures"
out_res.mkdir(parents=True, exist_ok=True); out_fig.mkdir(parents=True, exist_ok=True)

raw = pd.read_csv(args.results / "query_cost_raw.csv")
agg = raw.groupby(["structure", "distribution", "N"]).agg(
    query_ns_median=("query_ns", "median"), query_ns_min=("query_ns", "min"), query_ns_max=("query_ns", "max"),
    insert_ns_median=("insert_ns", "median"), insert_ns_min=("insert_ns", "min"), insert_ns_max=("insert_ns", "max"),
    visited_per_query=("visited_per_query", "first"), visited_unit=("visited_unit", "first"),
    tree_nodes=("tree_nodes", "first"), tree_leaves=("tree_leaves", "first"), tree_maxdepth=("tree_maxdepth", "first"),
    runs=("run", "nunique")).reset_index()
agg["query_spread_pct"] = (agg.query_ns_max - agg.query_ns_min) / agg.query_ns_median * 100
order = ["quadtree_teammate", "quadtree_pruned_HYPOTHETICAL", "grid_32x32", "linear_scan"]
agg["structure"] = pd.Categorical(agg.structure, order)
agg = agg.sort_values(["distribution", "structure", "N"])
agg.to_csv(out_res / "query_cost.csv", index=False)

col = {"quadtree_teammate": "#d94801", "quadtree_pruned_HYPOTHETICAL": "#9e9ac8", "grid_32x32": "#2b8cbe", "linear_scan": "#31a354"}
lab = {"quadtree_teammate": "Teammate quadtree (full traversal)", "quadtree_pruned_HYPOTHETICAL": "Pruned quadtree (hypothetical, not implemented)",
       "grid_32x32": "Fixed 32×32 grid", "linear_scan": "Linear scan of logged points"}
mk = {"quadtree_teammate": "o", "quadtree_pruned_HYPOTHETICAL": "^", "grid_32x32": "s", "linear_scan": "D"}
fig, axes = plt.subplots(2, 2, figsize=(12, 9), sharex=True)
for j, dist in enumerate(("uniform", "clustered")):
    ax, bx = axes[0, j], axes[1, j]
    for s in order:
        d = agg[(agg.distribution == dist) & (agg.structure == s)]
        ls = "--" if "HYPO" in s else "-"
        ax.errorbar(d.N, d.query_ns_median / 1000, yerr=[(d.query_ns_median - d.query_ns_min) / 1000, (d.query_ns_max - d.query_ns_median) / 1000],
                    color=col[s], marker=mk[s], ls=ls, label=lab[s], capsize=2, ms=5)
        bx.plot(d.N, d.visited_per_query + (0 if s != "linear_scan" else 1024), color=col[s], marker=mk[s], ls=ls, ms=5)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.grid(True, which="both", alpha=.3)
    ax.set_title(f"{dist.capitalize()} visit points"); ax.set_ylabel("Time per query (µs)")
    for x, t in ((600, "typical run\n(~600)"), (3600, "clustered run\n(~3,600)"), (400000, "PDF example\n(400k)")):
        ax.axvline(x, color="gray", ls=":", lw=1); ax.text(x, ax.get_ylim()[0] * 1.3, t, fontsize=7, ha="center", va="bottom", color="gray")
    bx.set_xscale("log"); bx.set_yscale("log"); bx.grid(True, which="both", alpha=.3)
    bx.set_ylabel("Items examined per query\n(nodes / cells / points + cells)"); bx.set_xlabel("Logged visit points N")
axes[0, 0].legend(fontsize=8, loc="upper left")
fig.suptitle("Server query cost: find least-visited unreserved region (median of 5 runs × 21 reps; bars = min–max)\n"
             "Teammate QuadTree.cpp compiled unmodified, g++ -O2, one pinned core", fontsize=11)
fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_fig / "query_cost.png", dpi=150)
print("wrote", out_res / "query_cost.csv", "and", out_fig / "query_cost.png")
