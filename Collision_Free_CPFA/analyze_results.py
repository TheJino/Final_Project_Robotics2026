import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon
from pathlib import Path

output = Path("results/analysis")
output.mkdir(parents=True, exist_ok=True)

baseline = pd.read_csv(
    "results/baseline/baseline_results.csv"
)

modified = pd.read_csv(
    "results/modified_v5/modified_results.csv"
)

distributions = ["Random", "Clustered", "Powerlaw"]

expected = {
    (d, s)
    for d in distributions
    for s in range(1, 51)
}

for df in [baseline, modified]:
    assert len(df) == 150
    assert not df.duplicated(["Distribution", "Seed"]).any()
    assert set(zip(df["Distribution"], df["Seed"])) == expected
    assert df["Score"].between(0, 256).all()

paired = baseline.merge(
    modified,
    on=["Distribution", "Seed"],
    suffixes=("_Original", "_Modified"),
    validate="one_to_one"
)

paired["Difference"] = (
    paired["Score_Modified"] -
    paired["Score_Original"]
)

summary = []

for label, dataset in [
    ("All Seeds", paired),
    ("Seeds 6-50", paired[paired["Seed"] > 5])
]:
    for distribution in distributions:

        data = dataset[
            dataset["Distribution"] == distribution
        ]

        a = data["Score_Original"]
        b = data["Score_Modified"]
        diff = b - a

        improvement = (
            (b.mean() - a.mean()) / a.mean()
        ) * 100

        p = (
            wilcoxon(b, a).pvalue
            if (diff != 0).any() else 1.0
        )

        summary.append({
            "Dataset": label,
            "Distribution": distribution,
            "Runs": len(data),
            "Original Mean": a.mean(),
            "Modified Mean": b.mean(),
            "Original Median": a.median(),
            "Modified Median": b.median(),
            "Original SD": a.std(),
            "Modified SD": b.std(),
            "Improvement (%)": improvement,
            "Wins": (diff > 0).sum(),
            "Ties": (diff == 0).sum(),
            "Losses": (diff < 0).sum(),
            "P-value": p
        })

summary = pd.DataFrame(summary)

summary.to_csv(
    output / "statistical_summary.csv",
    index=False
)

paired.to_csv(
    output / "paired_results.csv",
    index=False
)

print(summary.round(4).to_string(index=False))

# Box plots
fig, axes = plt.subplots(
    1, 3, figsize=(12, 5), sharey=True
)

for ax, distribution in zip(axes, distributions):

    data = paired[
        paired["Distribution"] == distribution
    ]

    boxes = ax.boxplot(
        [
            data["Score_Original"],
            data["Score_Modified"]
        ],
        tick_labels=["Original", "Modified"],
        patch_artist=True,
        showmeans=True
    )

    for patch, color in zip(
        boxes["boxes"], ["#94A3B8", "#2563EB"]
    ):
        patch.set_facecolor(color)

    ax.set_title(distribution)
    ax.grid(axis="y", alpha=0.25)

axes[0].set_ylabel("Resources Collected")

fig.suptitle(
    "Original CPFA vs. Modified CPFA"
)

plt.tight_layout()

plt.savefig(
    output / "boxplot_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()

# Average score comparison
means = paired.groupby("Distribution")[
    ["Score_Original", "Score_Modified"]
].mean().reindex(distributions)

means.columns = ["Original", "Modified"]

ax = means.plot(
    kind="bar",
    figsize=(9, 5),
    color=["#94A3B8", "#2563EB"],
    rot=0
)

ax.set_ylabel("Average Resources Collected")
ax.set_xlabel("Resource Distribution")
ax.set_title("Average Foraging Performance")
ax.grid(axis="y", alpha=0.25)

plt.tight_layout()

plt.savefig(
    output / "average_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()

print("\nAnalysis completed successfully.")
