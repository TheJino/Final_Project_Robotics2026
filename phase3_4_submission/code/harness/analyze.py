#!/usr/bin/env python3
"""Compare two experiment CSVs for Phase 4: box plots, % improvement, tests.

Wilcoxon signed-rank is the primary test because seeds 1-50 are reused for
every algorithm, so each seed is a paired observation. Mann-Whitney U is also
reported as an unpaired complement (useful if some seeds are missing on one
side). Both are two-sided.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats

DISTRIBUTIONS = ("random", "powerlaw", "clustered")


def load_csv(path: Path, label: str) -> pd.DataFrame:
    frame = pd.read_csv(path)
    required = {
        "variant",
        "distribution",
        "arena",
        "seed",
        "resources_collected",
        "sim_time",
        "wall_time",
    }
    missing = required - set(frame.columns)
    if missing:
        raise SystemExit(f"{path} is missing columns: {sorted(missing)}")
    frame = frame.copy()
    frame["resources_collected"] = pd.to_numeric(frame["resources_collected"], errors="coerce")
    frame["seed"] = pd.to_numeric(frame["seed"], errors="coerce").astype("Int64")
    frame = frame.dropna(subset=["resources_collected", "seed", "distribution"])
    frame["_label"] = label
    return frame


def percent_improvement(baseline: float, treatment: float) -> float:
    if baseline == 0:
        return float("inf") if treatment > 0 else 0.0
    return (treatment - baseline) / baseline * 100.0


def run_tests(base: pd.Series, treat: pd.Series) -> dict:
    """Return Wilcoxon (paired on seed intersection) and Mann-Whitney results."""
    base = base.dropna()
    treat = treat.dropna()
    paired = pd.concat([base.rename("baseline"), treat.rename("treatment")], axis=1).dropna()

    result: dict = {
        "n_baseline": int(base.count()),
        "n_treatment": int(treat.count()),
        "n_paired": int(len(paired)),
        "mean_baseline": float(base.mean()) if len(base) else float("nan"),
        "mean_treatment": float(treat.mean()) if len(treat) else float("nan"),
        "median_baseline": float(base.median()) if len(base) else float("nan"),
        "median_treatment": float(treat.median()) if len(treat) else float("nan"),
    }
    result["pct_mean"] = percent_improvement(result["mean_baseline"], result["mean_treatment"])
    result["pct_median"] = percent_improvement(result["median_baseline"], result["median_treatment"])

    if len(paired) >= 2 and not (paired["baseline"] == paired["treatment"]).all():
        try:
            w_stat, w_p = stats.wilcoxon(
                paired["treatment"],
                paired["baseline"],
                zero_method="wilcox",
                alternative="two-sided",
            )
            result["wilcoxon_stat"] = float(w_stat)
            result["wilcoxon_p"] = float(w_p)
        except ValueError as exc:
            result["wilcoxon_error"] = str(exc)
    else:
        result["wilcoxon_error"] = "need at least two paired seeds with a non-zero difference"

    if len(base) >= 1 and len(treat) >= 1:
        try:
            u_stat, u_p = stats.mannwhitneyu(
                treat, base, alternative="two-sided"
            )
            result["mannwhitney_stat"] = float(u_stat)
            result["mannwhitney_p"] = float(u_p)
        except ValueError as exc:
            result["mannwhitney_error"] = str(exc)
    return result


def format_p(value) -> str:
    if value is None or value != value:  # NaN
        return "NA"
    if value < 1e-4:
        return f"{value:.3e}"
    return f"{value:.4f}"


def plot_boxplots(
    baseline: pd.DataFrame,
    treatment: pd.DataFrame,
    arena: str,
    baseline_label: str,
    treatment_label: str,
    out_path: Path,
) -> None:
    distributions = [
        name
        for name in DISTRIBUTIONS
        if name in set(baseline["distribution"]) | set(treatment["distribution"])
    ]
    if not distributions:
        distributions = sorted(set(baseline["distribution"]) | set(treatment["distribution"]))

    fig, axes = plt.subplots(
        1, len(distributions), figsize=(4.2 * len(distributions), 4.8), sharey=True
    )
    if len(distributions) == 1:
        axes = [axes]

    for axis, dist in zip(axes, distributions):
        base_vals = baseline.loc[baseline["distribution"] == dist, "resources_collected"]
        treat_vals = treatment.loc[treatment["distribution"] == dist, "resources_collected"]
        data = [base_vals.dropna().tolist(), treat_vals.dropna().tolist()]
        boxes = axis.boxplot(
            data,
            tick_labels=[baseline_label, treatment_label],
            patch_artist=True,
            widths=0.55,
        )
        colors = ("#a6bddb", "#99d8c9")
        for patch, color in zip(boxes["boxes"], colors):
            patch.set_facecolor(color)
            patch.set_edgecolor("#333333")
        for key in ("whiskers", "caps", "medians"):
            for line in boxes[key]:
                line.set_color("#333333")
        axis.set_title(dist.replace("powerlaw", "power-law").title())
        axis.set_xlabel("")
        axis.grid(axis="y", linestyle=":", alpha=0.6)
        axis.spines["top"].set_visible(False)
        axis.spines["right"].set_visible(False)

    axes[0].set_ylabel("Resources collected")
    fig.suptitle(f"Resources collected by distribution ({arena} arena)", y=1.02)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare two CPFA experiment CSVs (Phase 4 figures and tests).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--baseline", required=True, type=Path, help="CSV for the original CPFA.")
    parser.add_argument("--treatment", required=True, type=Path, help="CSV for the new algorithm.")
    parser.add_argument("--baseline-label", default=None, help="Legend label for the baseline.")
    parser.add_argument("--treatment-label", default=None, help="Legend label for the new algorithm.")
    parser.add_argument("--arena", default=None,
                        help="Restrict to one arena (default: every common arena).")
    parser.add_argument("--outdir", type=Path, default=Path("results/figures"))
    args = parser.parse_args(argv)

    baseline = load_csv(args.baseline, "baseline")
    treatment = load_csv(args.treatment, "treatment")
    baseline_label = args.baseline_label or str(baseline["variant"].iloc[0])
    treatment_label = args.treatment_label or str(treatment["variant"].iloc[0])

    arenas = (
        [args.arena]
        if args.arena
        else sorted(set(baseline["arena"]).intersection(set(treatment["arena"])))
    )
    if not arenas:
        raise SystemExit("No arena in common between the two CSVs.")

    args.outdir.mkdir(parents=True, exist_ok=True)
    summary_rows = []

    for arena in arenas:
        base_a = baseline[baseline["arena"] == arena]
        treat_a = treatment[treatment["arena"] == arena]
        figure_path = args.outdir / f"boxplot_{arena}_{baseline_label}_vs_{treatment_label}.png"
        # Sanitize filename a little.
        figure_path = figure_path.with_name(
            "".join(ch if ch.isalnum() or ch in "-._" else "_" for ch in figure_path.name)
        )
        plot_boxplots(base_a, treat_a, arena, baseline_label, treatment_label, figure_path)
        print(f"Wrote {figure_path}")

        distributions = [
            name
            for name in DISTRIBUTIONS
            if name in set(base_a["distribution"]) | set(treat_a["distribution"])
        ] or sorted(set(base_a["distribution"]) | set(treat_a["distribution"]))

        print()
        print(f"=== {arena} arena: {treatment_label} vs {baseline_label} ===")
        header = (
            f"{'dist':12} {'n_pair':>6} {'mean_base':>10} {'mean_new':>10} {'d_mean%':>8} "
            f"{'med_base':>10} {'med_new':>10} {'d_med%':>8} {'Wilcox p':>10} {'MWU p':>10}"
        )
        print(header)
        print("-" * len(header))

        for dist in distributions:
            base_series = (
                base_a.loc[base_a["distribution"] == dist]
                .drop_duplicates(subset=["seed"])
                .set_index("seed")["resources_collected"]
            )
            treat_series = (
                treat_a.loc[treat_a["distribution"] == dist]
                .drop_duplicates(subset=["seed"])
                .set_index("seed")["resources_collected"]
            )
            result = run_tests(base_series, treat_series)
            result.update({"arena": arena, "distribution": dist})
            summary_rows.append(result)
            print(
                f"{dist:12} {result['n_paired']:6d} "
                f"{result['mean_baseline']:10.2f} {result['mean_treatment']:10.2f} "
                f"{result['pct_mean']:8.1f} "
                f"{result['median_baseline']:10.2f} {result['median_treatment']:10.2f} "
                f"{result['pct_median']:8.1f} "
                f"{format_p(result.get('wilcoxon_p')):>10} "
                f"{format_p(result.get('mannwhitney_p')):>10}"
            )

        print()
        print("Positive d_mean%/d_med% means the treatment collected more than the baseline.")
        print("Wilcoxon signed-rank is paired by seed. Mann-Whitney U is unpaired.")

    summary = pd.DataFrame(summary_rows)
    summary_path = args.outdir / "comparison_summary.csv"
    summary.to_csv(summary_path, index=False)
    print(f"Wrote {summary_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
