#!/usr/bin/env python3
"""Summarise the per-run quadtree activity from the raw ARGoS logs of the tm_phase12 variant.

Raw logs are large and not kept in the package. This writes the small summary
results/tm_phase12_quadtree_activity.csv: guided destinations chosen, uploads to the server, and the
final number of points in the shared tree, per distribution and seed.
Usage: python extract_quadtree_log_stats.py --logs <dir with tm_phase12/10x10/<dist>/seed_NNN.log>
"""
import argparse, re
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("--logs", type=Path, required=True)
ap.add_argument("--out", type=Path, default=ROOT / "results" / "tm_phase12_quadtree_activity.csv")
args = ap.parse_args()
rows = []
for dist in ("random", "powerlaw", "clustered"):
    for f in sorted((args.logs / "tm_phase12" / "10x10" / dist).glob("seed_*.log")):
        text = f.read_text(errors="replace")
        ups = re.findall(r"QuadTree Upload: (\d+) \| Total Visits: (\d+)", text)
        rows.append({"distribution": dist, "seed": int(f.stem.split("_")[1]),
                     "guided_destinations": text.count("QuadTree Destination"),
                     "uploads": len(ups), "final_tree_points": int(ups[-1][1]) if ups else 0})
df = pd.DataFrame(rows)
df.to_csv(args.out, index=False)
print(df.groupby("distribution")[["guided_destinations", "uploads", "final_tree_points"]].median())
print("wrote", args.out)
