# Provenance of the code in this directory

| Path | Origin |
|---|---|
| `teammate_phase12/source/{Base,CPFA}` | Teammate's modified CPFA with the adaptive quadtree: `Robotics_Final_Submission/source/` of https://github.com/TheJino/Final_Project_Robotics2026 at commit `316ea93`, **plus one added line** in `CPFA_loop_functions.cpp::PostExperiment()` that prints `CPFA_RESULT sim_time=... resources_collected=...` (used by the batch runner). |
| `teammate_baseline/source/{Base,CPFA}` | The teammate's own baseline: `Robotics_Final_Submission/baseline_source/source/` at the same commit, plus the same one-line `CPFA_RESULT` addition. |
| `teammate_*/CMakeLists.txt`, `build.sh`, `source/CMakeLists.txt` | Top-level build files from the upstream BCLab-UNM/CPFA-ARGoS repo, with the ARGoS 3.0.0-beta59 / GCC 13 compatibility changes (system ARGoS found by CMake, C++17, the static `CPhysicsEngine` clock API, `NestRadius` read from XML). The evolver (MPI, `ga-mpi/`) is not built and not included. |
| `patches/01_upstream_master_to_beta59_compat.patch` | `git diff` of upstream `master` against the beta59 compatibility changes. |
| `patches/02_teammate_baseline_to_phase12_quadtree.patch` | The algorithm: teammate's baseline vs. the quadtree version (QuadTree.{h,cpp}, controller and loop-function changes, CMake). |
| `patches/03_compat_to_teammate_baseline_overlay.patch` | The teammate's baseline source relative to the upstream-compat tree (shows how the teammate's lineage differs from upstream). |
| `harness/run_experiments.py`, `harness/analyze.py` | Batch runner and generic comparison script written for this project. |
| `harness/templates-teammate/` | Experiment XMLs derived from the teammate's `experiments/Baseline_{Random,Powerlaw,Clustered}.xml` (placeholders for seed and library paths). Used for all reported results. |
| `harness/templates-upstream-reference/` | Templates for the stock upstream CPFA configuration (used only for the reference upstream baseline). |
| `analysis/`, `scripts/`, `query_cost/` | Written for this project. |

The original CPFA-ARGoS code is by the BCLab at UNM (https://github.com/BCLab-UNM/CPFA-ARGoS); the upstream repository does not state a license, so check with its authors before redistributing the copied sources beyond the course.
