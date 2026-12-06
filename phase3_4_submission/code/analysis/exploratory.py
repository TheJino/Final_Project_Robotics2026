#!/usr/bin/env python3
"""Exploratory checks used in the report's discussion (not part of the required statistics).
 1. Does the per-seed score change (phase12 - baseline) correlate with how many guided trips the run made?
 2. How well do this laptop's per-seed scores agree with the teammate's Mac runs (same seeds)?
Writes results/exploratory.csv.
"""
from pathlib import Path
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "results"
b = pd.read_csv(R / "tm_baseline.csv"); t = pd.read_csv(R / "tm_phase12.csv")
act = pd.read_csv(R / "tm_phase12_quadtree_activity.csv")
mac_b = pd.read_csv(R / "reference_teammate_mac_baseline_results.csv")
mac_m = pd.read_csv(R / "reference_teammate_mac_modified_results.csv")
rows = []
for d in ("random", "powerlaw", "clustered"):
    bb = b[b.distribution == d].set_index("seed").resources_collected
    tt = t[t.distribution == d].set_index("seed").resources_collected
    aa = act[act.distribution == d].set_index("seed")
    df = pd.DataFrame({"diff": tt - bb, "guided": aa.guided_destinations, "base": bb, "new": tt}).dropna()
    rho, p = stats.spearmanr(df.guided, df["diff"])
    rows.append({"check": "spearman(guided_destinations, score_diff)", "distribution": d, "value": rho, "p": p,
                 "note": f"median guided trips {df.guided.median():.1f}, range {df.guided.min()}-{df.guided.max()}"})
    mb = mac_b[mac_b.Distribution.str.lower() == d].set_index("Seed").Score
    mm = mac_m[mac_m.Distribution.str.lower() == d].set_index("Seed").Score
    for label, linux, mac in (("baseline", bb, mb), ("phase12", tt, mm)):
        x = pd.concat([linux.rename("linux"), mac.rename("mac")], axis=1).dropna()
        rho, p = stats.spearmanr(x.linux, x.mac)
        rows.append({"check": f"spearman(linux_score, mac_score) {label}", "distribution": d, "value": rho, "p": p,
                     "note": f"n={len(x)}, identical scores for {(x.linux == x.mac).sum()} seeds"})
out = pd.DataFrame(rows); out.to_csv(R / "exploratory.csv", index=False)
print(out.round(4).to_string(index=False))
