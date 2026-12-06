# Phase 4 server query cost: quadtree vs linear scan vs fixed grid

PDF wording: "Include server query cost (time or number of nodes visited) vs. a linear scan and vs. the fixed grid."
The PDF's Phase 1 query is "find the least-visited leaf, weighted by distance from the nest, in about O(log n) instead of
scanning 400,000 points." The teammate's query is *not* distance-weighted (it picks the minimum visits/area leaf); that is
the same for all structures here, so the comparison is like for like.

## What is compared (operation = find least-visited unreserved region; insert one visit point)
| Name in CSV | What it is |
|---|---|
| `quadtree_teammate` | `QuadTree.{h,cpp}` from `code/teammate_phase12/source/Base`, compiled unmodified. `GetLeastVisitedRegion()` recurses into all 4 children of every unreserved node (full traversal). |
| `quadtree_pruned_HYPOTHETICAL` | **Not implemented by the teammate.** My own copy of the same split rule (8 points, max depth 5) with a cached "min leaf density below this node", so a query walks one root-to-leaf path. Ignores reservations. Shown only to indicate what an O(depth) query would cost. |
| `grid_32x32` | Fixed uniform grid, one counter per cell (32x32 = the quadtree's depth-5 resolution). Query scans 1,024 cells for the least-visited unreserved one. |
| `linear_scan` | Server keeps every logged point (24 B: x, y, t, like the controller's `VisitedPoint`). Query re-bins all N points into 32x32 cells, then takes the least-visited cell. |

Visited-per-query is nodes (quadtree), cells (grid), or points (linear scan; it also scans 1,024 cells). Node counts for the
real tree come from an instrumented mirror of the teammate's recursion, checked at every N to return the same node as the real
method (the program aborts on mismatch). The hypothetical tree is checked to return a leaf with the same density.

## Method
* `code/query_cost/query_cost.cpp`, `make` (g++ 13, `-std=c++17 -O2`). `-fno-access-control` is used only for the benchmark file so
  tree nodes can be counted; `QuadTree.cpp` is compiled normally and the originals are not edited. No ARGoS libraries needed.
* Points: N in {100, 200, 600, 1k, 3.6k, 10k, 30k, 100k, 200k, 400k} in the 10x10 m arena, two distributions:
  uniform, and clustered (4 Gaussian blobs, sigma 0.7 m, plus 10% uniform background). Same points in every run.
* Query time: batches of K queries (K auto-chosen so a batch lasts >= 3 ms; compiler barrier between queries), median of 21
  batches. Everything is unreserved (pure query cost; no `Reserve()` calls). Data is cache-warm.
* Insert time: build the structure from scratch with N points, time/N (amortised), median of 21 builds (7 for N >= 100k).
* The whole sweep was run 5 times, pinned to one core with `taskset -c 3` (laptop load average about 2 of 8 cores).
  `results/query_cost_raw.csv` has every run; `results/query_cost.csv` has the median across runs plus min/max (chart error bars).
* Realistic N: the real 12-min phase-1/2 runs (logs of `tm_phase12`, 150 runs) finished with these tree sizes:
  Random median 615 (range 393-946), Power-law median 1,065 (270-1,845), Clustered median 2,924 (862-4,050) points, and made
  only 17-39 least-visited queries per run (median 17 / 19 / 27). The PDF's 200 robots x 100 points x 20 trips = 400,000 is
  included as the largest N.

## Results (median over 5 runs; query time per call)
See `results/query_cost.csv` and `figures/query_cost.png`. Key rows, uniform points:

| Structure | N=600 | N=3,600 | N=400,000 | visited at N=400k |
|---|---|---|---|---|
| Teammate quadtree | 1.49 us | 7.8 us | 8.8 us | 1,365 nodes (= whole tree) |
| Fixed 32x32 grid | 0.76 us | 0.74 us | 0.78 us | 1,024 cells |
| Linear scan | 3.2 us | 16.6 us | 1,827 us | 400,000 points |
| Pruned quadtree (hypothetical) | 0.014 us | 0.013 us | 0.017 us | 21 nodes |

## Reading the results honestly
* The teammate's query is a **full traversal**, not O(log n). Its cost grows with the number of nodes, which grows with N until
  the depth-5 cap (4^0+...+4^5 = 1,365 nodes) is reached (about N >= 3,600 uniform, about 30,000 clustered). After that it is
  flat. So it is "bounded by a constant because of MAX_DEPTH = 5", not logarithmic.
* Versus a linear scan the quadtree wins at every N tested (2x at N=600, 2x at 3.6k, ~200x at 400k): the scan grows linearly
  (log-log slope 1.0), the tree flattens. This is the claim the PDF's 400,000-point example is making.
* Versus the fixed grid the quadtree does **not** win in time at 10x10: the grid is about 10x faster (0.75 us vs 8 us at
  saturation) and its insert is about 25x cheaper (4 ns vs 90-215 ns). The quadtree examines fewer items than the grid only
  while the tree is small (N below about 3,600 uniform / 30,000 clustered) and is faster in time only below roughly N = 300-400 (uniform; 200 vs 600 points straddle the grid).
  The adaptive structure's advantage is resolution adaptation and arena-size independence (the grid's cell size grows with the
  arena; this was not run at 40x40), not raw query speed at 10x10, which the PDF itself says a fine grid can handle.
* At the realistic scale (a few hundred to ~4,000 points, 17-39 queries per run) every structure answers in well under 20 us,
  so server query cost has no measurable effect on the robot results either way.
* A pruned/cached-minimum query (hypothetical) would be about 500x faster than the teammate's full traversal and would deliver the
  O(log n) behaviour the PDF describes (about 21 nodes), at the price of about 1.2-1.4x costlier inserts. It is not part of the
  teammate's code.
* Caveats: single machine, warm cache, no reservations (reserved subtrees would shorten the teammate's traversal), no
  distance-from-nest weighting, linear scan defined as re-binning raw points. Run-to-run spread of individual points is
  usually 5-30% (a few small-N points higher); medians and the scaling shape were stable.
