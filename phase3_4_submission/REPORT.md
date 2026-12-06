# Informed Search for Foraging Robot Swarms: Phases 3–4 (Experiments, Analysis, Query Cost)

*Course project report. Phase 1–2 implementation (adaptive quadtree, guided travel, reservations): teammate ([TheJino/Final_Project_Robotics2026](https://github.com/TheJino/Final_Project_Robotics2026), commit `316ea93`). Phase 0 harness, Phase 3 experiments, Phase 4 analysis and this report: Ian Fedele. Date of runs: 6 Dec 2026.*

## Abstract

CPFA robots return to pheromone-marked clusters and leave parts of the arena unvisited. Our team added a shared adaptive quadtree of visited locations and sent some uninformed robots to the least-visited region, with 60 s reservations. We compared this "Phase 1–2" version against the same code without those changes, in ARGoS 3.0.0-beta59 (10×10 m arena, 24 robots, 256 resources, 12 min), using 50 paired seeds on each of the Random, Power-law and Clustered distributions.
**We did not find a significant overall improvement.** Mean resources collected changed by +0.2% (Random), +6.4% (Power-law, Wilcoxon p = 0.071) and −8.1% (Clustered, p = 0.0028, a significant *decrease*).
For server query cost, the quadtree is up to about 200× cheaper than a linear scan of 400,000 logged points, but it is not cheaper than a fixed 32×32 grid at this arena size, and the implemented query is a full traversal of the tree (bounded by depth 5), not O(log n).

## 1. Problem and requirements

The project brief ("Informed Search for Foraging Robot Swarms") asks for a more efficient way to store visited locations so a central server can quickly find an unvisited region, because pheromones keep pulling CPFA robots back to known clusters. Deliverables: (1) implement the algorithm; (2) run Random, Power-law and Clustered experiments with a 10×10 m arena, 0.25 m nest radius, 256 resources, 24 robots, 12 minutes and 50 runs per distribution; (3) compare against the original CPFA with box plots and percentage improvement in resources collected. Phase 4 additionally asks for percentage improvement in mean and median, a significance test (Wilcoxon or Mann–Whitney), server query cost versus a linear scan and versus the fixed grid, and a short demo video or GIF.

Status against the brief:

| Requirement | Status |
|---|---|
| Phase 1 adaptive quadtree, least-visited query, reservations, guided travel (Phase 2) | Implemented by teammate (Section 2); optional decay and "send only new cells" **not** implemented |
| 50 × 3 baseline trials, seeds 1–50 reused | Done (Section 3) |
| 50 × 3 trials with the new algorithm | Done |
| Ablations (quadtree alone vs. with reservations) | **Not done** (the code has no switches) |
| Optional 40×40 arena | **Not done** |
| Box plots, % improvement of mean and median, significance tests | Done (Section 4) |
| Query cost vs. linear scan and fixed grid | Done (Section 6) |
| Demo video or GIF of coverage | **Not produced** |

## 2. What was implemented (Phases 1–2)

**Baseline CPFA.** Robots leave the nest, search, pick up resources and lay pheromone waypoints; a central server shares them. After dropping off food at the nest a robot chooses its own site fidelity, a shared pheromone, or a new random search. In the baseline, a random search means walking toward a random point on a random arena wall.

**Teammate's Phase 1–2 additions** (source: `code/teammate_phase12/source/`; the diff against the teammate's own baseline is `code/patches/02_teammate_baseline_to_phase12_quadtree.patch`):

* **Visit logging (robot side).** While in the SEARCHING state each robot records its position once per second (simulated time) in a local list, skipping a position within 0.15 m of one it already logged in the same list. The list is uploaded to the server when the robot gets back to the nest (after finding food or giving up) and then cleared.
* **Adaptive quadtree (server side), `source/Base/QuadTree.{h,cpp}`.** One shared tree covers the arena (hard-coded to −5…5 m in x and y). Each node stores a visit count and the last-visited time (the time is stored but not used by the query). A leaf stores points until it has 8, then splits into four children (maximum depth 5, i.e. 32×32 finest cells). At maximum depth only the count is kept. The tree is reset at every trial.
* **Query.** `GetLeastVisitedRegion()` returns the unreserved leaf with the smallest visits per unit area. It recurses into all four children of every unreserved node (see Section 6). It does **not** weight by distance from the nest, which the brief suggests.
* **Guided travel.** In `SetRandomSearchLocation()`, if the tree holds at least 8 visits, the robot with probability 25% asks for the least-visited region, travels to its center and then starts the normal search; otherwise it uses the baseline's random wall target. This function is only reached when the robot did not choose site fidelity or a pheromone, so coverage search only applies to robots with no useful pheromone, as the brief suggests ("Balance against pheromones"), but the 25% is a fixed constant, not tuned.
* **Reservations.** When a region is chosen it is marked reserved for 60 s of simulated time and cannot be returned by another query. There is no early release.

**Not implemented / deviations from the brief:** optional decay of visit counts; "only send new cells" (each robot de-duplicates only against its own list, so the server receives repeated visits to the same place from different robots); distance-from-nest weighting; ablation switches; any retuning or re-evolution of the CPFA parameters for the new behavior (both variants use the same parameter set); arena bounds are hard-coded, so the optional 40×40 arena would need code changes. The guided-travel code returns before the baseline's "randomly switch to searching" check, so a robot on a guided trip does not scan for food until it arrives (resources are only detected in the SEARCHING state).

## 3. Experimental setup

| Item | Value |
|---|---|
| Simulator | ARGoS 3.0.0-beta59, headless (`argos3 -z`) |
| Arena / robots / resources / duration | 10×10 m; 24 foot-bots; 256 resources; 720 s (12 min) |
| Nest radius | effective 0.25 m (the teammate's code multiplies the XML value 0.137165 by √log₂(arena width) = 1.82) |
| Distributions | Random, Power-law, Clustered (4 clusters of 8×8 resources) |
| Seeds | 1–50, the same seeds for both variants (paired) |
| Total trials | 2 variants × 3 distributions × 50 seeds = 300 |
| Tick rate | 32 ticks/s (the teammate's configuration) |
| CPFA parameters | Teammate's parameter set (P(switch to search) 0.7231, P(return) 0.01476, uninformed-search variation 2.819, informed-search decay 0.2058, site fidelity 14.15, pheromone laying 14.70, pheromone decay 0.02451); identical for both variants and not re-evolved |
| Machine | Dell XPS 13 9300, Intel Core i7-1065G7 (4 cores / 8 threads), 15 GB RAM, Linux Mint 22.3 (kernel 7.0.0-34), GCC 13.3, Python 3.12.3 |
| Parallelism | 6 simultaneous ARGoS processes; about 25 s per trial (baseline mean 25.0 s, Phase 1–2 mean 26.9 s), about 22 min for all 300 trials |

**Baseline choice.** The comparison baseline is the teammate's own `baseline_source/` (the code they started from), built with the identical configuration, not the stock upstream CPFA-ARGoS repository. We ran the upstream CPFA first (150 trials; mean Random 42.7, Power-law 53.5, Clustered 53.3) but its numbers are **not comparable** with the new algorithm: the teammate's code descends from a different lineage (it has a `Nest` class and a LED actuator and different control logic such as 5-second gating of some decisions), and the configurations differ (16 vs. 32 ticks/s, different CPFA parameters, different robot start layout, nest radius handling). Using upstream as the baseline would mix those differences into the "improvement". The upstream results are kept in `results/reference_upstream_cpfa_baseline_NOT_COMPARABLE.csv` for reference only. Both code trees are built from the same top-level build files (`code/patches/01_upstream_master_to_beta59_compat.patch` records the changes needed for beta59: system ARGoS in CMake, C++17, the static physics-clock API, `NestRadius` from XML) plus one added `CPFA_RESULT` output line used by the batch runner.

**Harness.** `code/harness/run_experiments.py` writes one XML per trial from a template (seed, library paths), runs `argos3`, parses the `CPFA_RESULT` line and appends a row to a CSV. It is resumable and parallel. Before the full run we checked that the build reproduces itself: re-running seeds 1–2 gave identical scores (this was repeated from the final package layout).

## 4. Results

![Box plots: baseline vs. Phase 1–2, 50 paired seeds per distribution](figures/tm_comparison_boxplot.png)

*Figure 1. Resources collected per run. Each dot is one seed, the box is the interquartile range, the orange line is the median and the diamond is the mean.*

**Table 1. Resources collected (50 runs each).**

| Distribution | Baseline mean ± SD | Baseline median | Baseline range | Phase 1–2 mean ± SD | Phase 1–2 median | Phase 1–2 range |
|---|---|---|---|---|---|---|
| Random | 64.42 ± 7.40 | 64 | 50–81 | 64.56 ± 9.49 | 64 | 45–93 |
| Power-law | 69.52 ± 10.46 | 69 | 49–92 | 73.96 ± 14.80 | 71 | 45–115 |
| Clustered | 91.52 ± 25.04 | 101.5 | 37–128 | 84.12 ± 23.21 | 92 | 37–125 |

**Table 2. Improvement and significance (Phase 1–2 relative to baseline; positive = more resources).**

| Distribution | Δ mean | Δ median | Mean paired difference (95% bootstrap CI) | Wilcoxon signed-rank p | Mann–Whitney U p | Wins / ties / losses |
|---|---|---|---|---|---|---|
| Random | +0.22% | +0.00% | +0.14 [−2.24, +2.68] | 0.8611 | 0.9532 | 23 / 4 / 23 |
| Power-law | +6.39% | +2.90% | +4.44 [+0.08, +8.84] | 0.0713 | 0.2182 | 25 / 4 / 21 |
| Clustered | −8.09% | −9.36% | −7.40 [−12.44, −2.38] | 0.0028 | 0.0348 | 14 / 2 / 34 |

Wilcoxon signed-rank (paired by seed, two-sided) is the primary test; Mann–Whitney U (unpaired, two-sided) is given as a complement. Percentages are (Phase 1–2 − baseline) / baseline. "Wins" means Phase 1–2 collected more on that seed. With three distributions tested, a Bonferroni threshold would be 0.0167: the Clustered decrease still passes (adjusted p ≈ 0.0085), the Power-law result does not.

## 5. Discussion

* **No overall gain.** Random shows no difference at all (mean +0.14 resources, 23 wins vs. 23 losses). In Random the resources are uniformly spread and the baseline's random wall search already covers the arena, so there is little for coverage-directed search to fix.
* **Power-law: a trend, not a result.** Phase 1–2 collected 6.4% more on average (+2.9% in the median) and won 25 of 46 non-tied seeds; the Wilcoxon p-value is 0.071 and the Mann–Whitney p-value is 0.218. The bootstrap interval for the mean paired difference only just excludes zero (+0.08 to +8.84), so we describe this as suggestive. The spread also increased (SD 10.5 → 14.8). An exploratory check found that, within the Phase 1–2 runs, seeds with more guided trips tended to gain more over the baseline (Spearman ρ = 0.51, p = 0.0002, n = 50). This is not causal evidence, since runs that make more trips are also runs that make more nest returns.
* **Clustered: a significant decrease.** The mean fell by 8.1% and the median by 9.4%; Phase 1–2 lost on 34 of 48 non-tied seeds (Wilcoxon p = 0.0028, Mann–Whitney p = 0.035). A plausible mechanism, *which we did not test with an ablation*, comes from the code. Guided trips only occur for robots with no pheromone or site fidelity. In the baseline such a robot walks toward a wall and may switch to searching (and detect food) within seconds, whereas on a guided trip the robot returns before the "switch to searching" check and travels to the region center without scanning. In a layout where almost all resources sit in four dense patches, the least-visited region is likely empty, so a quarter of these trips would spend time that the baseline spends searching. The seed-level data do not confirm this: in Clustered the per-seed score change is not correlated with the number of guided trips (ρ = 0.13, p = 0.36), so the explanation remains a hypothesis. Clustered also has the highest variance in both variants (SD about 25).
* **High variance and a platform caveat.** Scores vary by 40–90 resources between seeds in Clustered, so 50 runs give wide confidence intervals. The teammate ran the same pair of code versions on their Mac (their summary is in `results/reference_teammate_mac_statistical_summary.csv`) and found means of 64.4 → 64.4 (Random), 68.8 → 71.0 (Power-law) and 87.4 → 83.8 (Clustered), with p-values of 0.82, 0.20 and 0.32 (their summary file does not say which test). These means are close to ours but the Clustered decrease was not significant there. Per-seed scores do not carry over between machines (Spearman correlation of this laptop's scores with the Mac's scores for the same seeds: between −0.01 and 0.15 for Random and Power-law, 0.46 baseline / 0.23 Phase 1–2 for Clustered), because the simulation is chaotic and the ARGoS versions differ. Only the distribution-level statistics should be compared across machines. On this evidence the Phase 1–2 algorithm does not give a reliable improvement, and the sign of its effect depends on the distribution.

## 6. Server query cost

The brief asks for server query cost (time or nodes visited) versus a linear scan and the fixed grid. We wrote a standalone C++17 microbenchmark (`code/query_cost/`, built with `-O2`) that compiles the teammate's `QuadTree.cpp` unmodified and times the query the algorithm uses (find the least-visited unreserved region) and inserting a visit point, on four structures: (a) the teammate's quadtree; (a′) a **hypothetical** pruned quadtree that we wrote for comparison (same split rule, with a cached minimum density per node; ignores reservations; *not* in the teammate's code); (b) a linear scan over all logged visit points (each query re-bins all N points into 32×32 cells and picks the least-visited cell); (c) a fixed 32×32 grid (the quadtree's depth-5 resolution) with one counter per cell. Points were uniform or clustered (4 Gaussian blobs plus 10% uniform background), with N from 100 to 400,000. Each query time is the median of 21 batches; the whole sweep was repeated 5 times pinned to one core. The real 12-minute Phase 1–2 runs ended with a median of 615 (Random), 1,065 (Power-law) and 2,924 (Clustered) points in the tree (range 270–4,050), and made only 17–27 guided queries per run (median per distribution; at most 39), so N = 600 and N = 3,600 are the realistic sizes. N = 400,000 is the brief's own example (200 robots × 100 points × 20 trips).

![Server query cost versus number of logged points](figures/query_cost.png)

*Figure 2. Top: time per query (log–log). Bottom: nodes, cells or points examined per query. Error bars are the min–max of the 5 runs.*

**Table 3. Time per query, uniform points** (clustered points: Table 3b below).

| Structure | N = 600 | N = 3,600 | N = 400,000 | Items examined at N = 400,000 | Insert per point at N = 400,000 |
|---|---|---|---|---|---|
| Teammate quadtree (full traversal) | 1.49 µs | 7.80 µs | 8.84 µs | 1,365 nodes | 112.5 ns |
| Pruned quadtree (hypothetical) | 0.014 µs | 0.013 µs | 0.017 µs | 21 nodes | 135.2 ns |
| Fixed 32×32 grid | 0.763 µs | 0.739 µs | 0.777 µs | 1,024 cells | 4.5 ns |
| Linear scan of logged points | 3.18 µs | 16.64 µs | 1,827 µs | 400,000 points | 28.2 ns |

**Table 3b. Clustered points.**

| Structure | N = 600 | N = 3,600 | N = 400,000 | Items examined at N = 400,000 | Insert per point at N = 400,000 |
|---|---|---|---|---|---|
| Teammate quadtree (full traversal) | 1.56 µs | 3.98 µs | 8.29 µs | 1,365 nodes | 89.8 ns |
| Pruned quadtree (hypothetical) | 0.011 µs | 0.014 µs | 0.013 µs | 21 nodes | 116.9 ns |
| Fixed 32×32 grid | 0.782 µs | 0.767 µs | 0.772 µs | 1,024 cells | 4.7 ns |
| Linear scan of logged points | 3.34 µs | 16.36 µs | 1,812 µs | 400,000 points | 5.8 ns |

(The linear scan's insert is a vector append, so its 6–28 ns varies with memory allocation.)

**Scaling.** The linear scan grows linearly with N (log–log slope 1.0). The teammate's quadtree grows with the number of nodes until the depth-5 cap of 1,365 nodes is reached (about N ≥ 3,600 for uniform points and about 30,000 for clustered ones) and is flat after that. The grid is constant. At N = 400,000 the quadtree is about 200× faster than the linear scan.

**Honest interpretation.**

1. The quadtree's query is a **full traversal**, not O(log n): `GetLeastVisitedRegion()` recurses into all four children of every unreserved node. Its cost is bounded by a constant (1,365 nodes) only because `MAX_DEPTH = 5` caps the tree. The brief's "about O(log n)" is therefore not what is implemented.
2. The quadtree clearly beats scanning raw points (2× at N = 600, 2× at 3,600, about 200× at 400,000), which supports the brief's 400,000-point motivation.
3. At 10×10 m it does **not** beat a fixed 32×32 grid: the grid is about 10× faster per query at saturation (0.78 µs vs. 8–9 µs) and its insert is about 20–25× cheaper. The tree examines fewer items than the grid only while it is small (below roughly 3,600 uniform or 10,000–30,000 clustered points) and is faster in time only below about N ≈ 300–400. The quadtree's advantage is that its resolution adapts to the data and does not depend on arena size, which the brief itself notes; we did not measure a larger arena.
4. At realistic sizes (hundreds to about 4,000 points, typically 17–27 guided queries per run) every structure answers in well under 20 µs, so query cost has no measurable effect on the robot scores.
5. **Suggestion:** caching the minimum leaf density per node (updated along the insert path) lets a query follow one path of about 21 node reads, about 500× faster than the full traversal, for about 1.2–1.4× the insert cost. This would deliver the O(depth) behavior the brief describes. It is a hypothetical variant measured only in the microbenchmark.

Caveats: one machine, warm cache, no reservations (reserved subtrees would shorten the teammate's traversal), no distance-from-nest weighting, and the linear scan is defined as re-binning raw points. Run-to-run spread of individual points is typically 5–30% (median across points about 11–16%); a few small-N points vary by more. Medians and the scaling shape were stable.

## 7. Limitations

* **No ablations.** The code has no switches, so we cannot separate the effect of the quadtree-guided trips from the effect of reservations; the clustered-drop mechanism in Section 5 is untested.
* **No 40×40 arena.** The scalability argument for the adaptive tree was therefore not tested; the tree bounds are hard-coded to a 10×10 m arena, and the nest-radius scaling in the code would give about 0.32 m rather than 0.25 m at 40×40.
* **Single machine, one build environment.** All 300 trials ran on one laptop. Results differ per seed from the teammate's Mac runs (Section 5).
* **Parameters not re-tuned.** The CPFA parameters were evolved for the original behavior and were not re-evolved for the new algorithm, so the comparison may favor the baseline. The guided-travel probability (25%), the 8-visit minimum, the 60 s reservation and the tree limits are untuned constants.
* **Implementation gaps.** No travel timeout on a guided trip; no early release of reservations; visit uploads are not de-duplicated across robots; no distance-from-nest weighting; no decay.
* **Statistics.** 50 paired seeds; three tests without a global correction (Bonferroni noted above); the bootstrap and the correlation checks are exploratory.
* **No demo video or GIF** of coverage was produced.

## 8. Future work

1. Add XML parameters for the ablations (quadtree travel on/off, reservations on/off, guided probability, reservation time) and run them: 150 trials each.
2. Remove the guided-travel blind spot: let the robot scan for food while travelling, or switch to searching on the way.
3. Weight the query by distance from the nest as the brief specifies, apply guided search mainly when pheromone recruitment drops off, and tune or re-evolve the parameters with the GA.
4. Make the arena bounds a parameter and run the optional 40×40 arena, where the adaptive tree should matter most.
5. Cache the minimum density per node to make the query O(depth); add count decay and "send only new cells" uploads.
6. Produce a coverage visualization or short demo video.

## 9. Reproducibility

Everything needed is in this repository: `README.md` has the exact build and run commands; `code/` has both code trees, the patches against upstream, the harness, the XML templates, the analysis scripts and the query-cost benchmark; `results/` has every CSV used in the tables above; `figures/` has the two figures. The raw ARGoS logs are not included (large); `results/tm_phase12_quadtree_activity.csv` is a small summary of them.
