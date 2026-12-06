#!/usr/bin/env python3
"""Phase 4 comparison: teammate baseline vs teammate Phase 1-2 algorithm.

Reads results/tm_baseline.csv and results/tm_phase12.csv (50 paired seeds x 3 distributions),
writes results/tm_comparison_summary.csv and figures/tm_comparison_boxplot.png.
Use --outdir to write somewhere else (e.g. to re-check the numbers without touching the package).
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
DISTS = ("random", "powerlaw", "clustered")
LABELS = {"random": "Random", "powerlaw": "Power-law", "clustered": "Clustered"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, default=ROOT / "results")
    ap.add_argument("--outdir", type=Path, default=None, help="default: results/ and figures/ of the package")
    args = ap.parse_args()
    out_res = args.outdir if args.outdir else args.results
    out_fig = args.outdir if args.outdir else ROOT / "figures"
    out_res.mkdir(parents=True, exist_ok=True); out_fig.mkdir(parents=True, exist_ok=True)

    base = pd.read_csv(args.results / "tm_baseline.csv")
    treat = pd.read_csv(args.results / "tm_phase12.csv")
    boot_rng = np.random.default_rng(2026)

    rows = []
    for dist in DISTS:
        b = (base[base.distribution == dist].drop_duplicates("seed").set_index("seed")["resources_collected"].astype(float).sort_index())
        t = (treat[treat.distribution == dist].drop_duplicates("seed").set_index("seed")["resources_collected"].astype(float).sort_index())
        paired = pd.concat([b.rename("baseline"), t.rename("treatment")], axis=1).dropna()
        w_stat, w_p = stats.wilcoxon(paired.treatment, paired.baseline, zero_method="wilcox", alternative="two-sided")
        u_stat, u_p = stats.mannwhitneyu(t, b, alternative="two-sided")
        diff = (paired.treatment - paired.baseline).to_numpy()
        boots = [boot_rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(10000)]
        rows.append({
            "distribution": dist, "n_paired": int(len(paired)),
            "mean_baseline": b.mean(), "mean_phase12": t.mean(),
            "std_baseline": b.std(ddof=1), "std_phase12": t.std(ddof=1),
            "median_baseline": b.median(), "median_phase12": t.median(),
            "min_baseline": b.min(), "max_baseline": b.max(), "min_phase12": t.min(), "max_phase12": t.max(),
            "pct_improvement_mean": (t.mean() - b.mean()) / b.mean() * 100,
            "pct_improvement_median": (t.median() - b.median()) / b.median() * 100,
            "wilcoxon_stat": float(w_stat), "wilcoxon_p": float(w_p),
            "mannwhitney_stat": float(u_stat), "mannwhitney_p": float(u_p),
            "wins": int((paired.treatment > paired.baseline).sum()),
            "ties": int((paired.treatment == paired.baseline).sum()),
            "losses": int((paired.treatment < paired.baseline).sum()),
            # extra columns (added for the report)
            "mean_paired_diff": float(diff.mean()),
            "mean_paired_diff_ci95_lo": float(np.percentile(boots, 2.5)),
            "mean_paired_diff_ci95_hi": float(np.percentile(boots, 97.5)),
        })
    summary = pd.DataFrame(rows)
    summary.to_csv(out_res / "tm_comparison_summary.csv", index=False)
    print(summary[["distribution", "mean_baseline", "mean_phase12", "pct_improvement_mean", "median_baseline", "median_phase12",
                   "pct_improvement_median", "wilcoxon_p", "mannwhitney_p", "wins", "ties", "losses"]].round(4).to_string(index=False))

    # ---- side-by-side box plot, jittered points, mean markers
    rng = np.random.default_rng(42)
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 5.0), sharey=True)
    box_colors = ("#9ecae1", "#a1d99b")
    for ax, dist in zip(axes, DISTS):
        b = base.loc[base.distribution == dist, "resources_collected"].to_numpy(dtype=float)
        t = treat.loc[treat.distribution == dist, "resources_collected"].to_numpy(dtype=float)
        bp = ax.boxplot([b, t], positions=[1, 2], widths=0.55, patch_artist=True, showfliers=False,
                        medianprops=dict(color="#d94801", linewidth=2), whiskerprops=dict(color="#333333"),
                        capprops=dict(color="#333333"), boxprops=dict(edgecolor="#333333"))
        for patch, color in zip(bp["boxes"], box_colors):
            patch.set_facecolor(color); patch.set_alpha(0.85)
        for x, vals, color in zip((1, 2), (b, t), ("#2b6cb0", "#2f855a")):
            ax.scatter(np.full(len(vals), x) + rng.uniform(-0.12, 0.12, size=len(vals)), vals, s=18, alpha=0.65,
                       color=color, edgecolors="none", zorder=3)
            ax.scatter([x], [np.mean(vals)], marker="D", s=55, color="#222222", edgecolors="white", linewidths=0.6,
                       zorder=4, label="Mean" if x == 1 else None)
        ax.set_xticks([1, 2], ("Baseline", "Phase 1–2"))
        ax.set_title(LABELS[dist], fontsize=12)
        ax.grid(axis="y", linestyle=":", alpha=0.65)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
        ax.set_xlim(0.5, 2.5)
    axes[0].set_ylabel("Resources collected")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper right", frameon=False, fontsize=9)
    fig.suptitle("CPFA baseline vs. Phase 1–2 coverage search\n24 robots, 10×10 m arena, 50 paired seeds, 12 minutes", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    fig.savefig(out_fig / "tm_comparison_boxplot.png", dpi=160, bbox_inches="tight")
    print("wrote", out_res / "tm_comparison_summary.csv", "and", out_fig / "tm_comparison_boxplot.png")


if __name__ == "__main__":
    main()
