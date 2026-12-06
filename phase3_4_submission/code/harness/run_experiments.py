#!/usr/bin/env python3
"""Batch-run CPFA (or a drop-in variant) in ARGoS and log resources collected.

The runner is algorithm-agnostic: it only cares about the experiment XML, the
two shared libraries (controller + loop functions), and the CPFA_RESULT line
that the loop function prints at the end of a trial. Teammates can point
--controller-library and --loop-library at a different build once their
Phase 1/2 code is ready, and reuse the same seeds so comparisons stay paired.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent
DEFAULT_REPO = Path.home() / "Robotics" / "CPFA-ARGoS"
DEFAULT_CONTROLLER = DEFAULT_REPO / "build" / "source" / "CPFA" / "libCPFA_controller"
DEFAULT_LOOP = DEFAULT_REPO / "build" / "source" / "CPFA" / "libCPFA_loop_functions"

DISTRIBUTIONS = ("random", "powerlaw", "clustered")
CSV_FIELDS = (
    "variant",
    "distribution",
    "arena",
    "seed",
    "resources_collected",
    "sim_time",
    "wall_time",
)

RESULT_RE = re.compile(
    r"CPFA_RESULT\s+sim_time=(?P<sim_time>[-+0-9.eE]+)\s+"
    r"resources_collected=(?P<resources>[-+0-9.eE]+)"
)
# Upstream printf("%f, %f\n", sim_time, score) fallback.
LEGACY_RE = re.compile(
    r"(?m)^(?P<sim_time>[-+0-9.eE]+),\s*(?P<resources>[-+0-9.eE]+)\s*$"
)


@dataclass(frozen=True)
class Job:
    variant: str
    distribution: str
    arena: str
    seed: int


def parse_seeds(spec: str) -> list[int]:
    """Parse '1-50', '1,2,5', or a mix like '1-3,10'."""
    seeds: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            start, end = int(start_s), int(end_s)
            if end < start:
                raise argparse.ArgumentTypeError(f"bad seed range: {part}")
            seeds.extend(range(start, end + 1))
        else:
            seeds.append(int(part))
    if not seeds:
        raise argparse.ArgumentTypeError("no seeds given")
    # Preserve order, drop duplicates.
    seen: set[int] = set()
    unique: list[int] = []
    for seed in seeds:
        if seed not in seen:
            seen.add(seed)
            unique.append(seed)
    return unique


def parse_distributions(spec: str) -> list[str]:
    if spec.strip().lower() in {"all", "*"}:
        return list(DISTRIBUTIONS)
    values = [item.strip().lower() for item in spec.split(",") if item.strip()]
    unknown = [item for item in values if item not in DISTRIBUTIONS]
    if unknown:
        raise argparse.ArgumentTypeError(
            f"unknown distribution(s) {unknown}; choose from {list(DISTRIBUTIONS)}"
        )
    return values


def library_path(path: Path) -> str:
    """ARGoS accepts a library path with or without the .so suffix."""
    path = path.expanduser().resolve()
    if path.suffix == ".so":
        return str(path.with_suffix(""))
    # Also accept a path that already omits .so but the file is name.so
    if not path.exists() and path.with_suffix(".so").exists():
        return str(path)
    if path.exists():
        return str(path.with_suffix("") if path.suffix == ".so" else path)
    return str(path)


def load_done(csv_path: Path, variant: str) -> set[tuple[str, str, int]]:
    """Return (distribution, arena, seed) already recorded for this variant."""
    done: set[tuple[str, str, int]] = set()
    if not csv_path.is_file():
        return done
    with csv_path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if row.get("variant") != variant:
                continue
            try:
                done.add((row["distribution"], row["arena"], int(row["seed"])))
            except (KeyError, ValueError):
                continue
    return done


def parse_output(text: str) -> tuple[float, float]:
    match = None
    for match in RESULT_RE.finditer(text):
        pass
    if match:
        return float(match.group("resources")), float(match.group("sim_time"))
    match = None
    for match in LEGACY_RE.finditer(text):
        pass
    if match:
        return float(match.group("resources")), float(match.group("sim_time"))
    raise ValueError("no CPFA_RESULT (or legacy score line) found in ARGoS output")


def render_xml(template: Path, dest: Path, mapping: dict[str, str]) -> None:
    text = template.read_text()
    for key, value in mapping.items():
        text = text.replace("{" + key + "}", str(value))
    leftover = re.findall(r"\{([A-Z_]+)\}", text)
    # Ignore leftover tokens that appear only inside the HTML/XML comments
    # describing the placeholders themselves; fail if any remain in tags.
    tag_leftovers = [
        token
        for token in leftover
        if re.search(r'<[^!>][^>]*\{' + token + r'\}', text)
        or re.search(r'=\s*"\{' + token + r'\}"', text)
    ]
    if tag_leftovers:
        raise RuntimeError(f"{template} still has unsubstituted placeholders: {tag_leftovers}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text)


def append_row(csv_path: Path, row: dict, lock: threading.Lock) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with lock:
        new_file = not csv_path.is_file()
        with csv_path.open("a", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            if new_file:
                writer.writeheader()
            writer.writerow({field: row[field] for field in CSV_FIELDS})
            handle.flush()
            os.fsync(handle.fileno())


def library_search_paths(controller: Path, loop: Path, repo: Path) -> str:
    dirs = [
        controller.expanduser().resolve().parent,
        loop.expanduser().resolve().parent,
        (repo / "build" / "source" / "Base").resolve(),
        (repo / "build" / "source" / "CPFA").resolve(),
        Path("/usr/local/lib/argos3"),
    ]
    existing = [str(path) for path in dirs if path.is_dir()]
    current = os.environ.get("LD_LIBRARY_PATH", "")
    parts = existing + ([current] if current else [])
    # Preserve order, drop duplicates.
    seen: set[str] = set()
    unique: list[str] = []
    for part in parts:
        if part not in seen:
            seen.add(part)
            unique.append(part)
    return os.pathsep.join(unique)


def run_job(
    job: Job,
    args: argparse.Namespace,
    csv_path: Path,
    lock: threading.Lock,
) -> tuple[Job, str]:
    template = (
        Path(args.templates_dir)
        / f"cpfa_{job.arena}_{job.distribution}.xml"
    )
    if not template.is_file():
        raise FileNotFoundError(f"missing template: {template}")

    work_xml = (
        Path(args.work_dir)
        / job.variant
        / job.arena
        / job.distribution
        / f"seed_{job.seed:03d}.xml"
    )
    log_path = (
        Path(args.log_dir)
        / job.variant
        / job.arena
        / job.distribution
        / f"seed_{job.seed:03d}.log"
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)

    render_xml(
        template,
        work_xml,
        {
            "RANDOM_SEED": str(job.seed),
            "CONTROLLER_LIBRARY": library_path(Path(args.controller_library)),
            "LOOP_LIBRARY": library_path(Path(args.loop_library)),
            "RESULTS_DIRECTORY": str(Path(args.results_dir).resolve()),
            "MAX_SIM_SECONDS": str(args.max_sim_seconds),
        },
    )

    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = library_search_paths(
        Path(args.controller_library),
        Path(args.loop_library),
        Path(args.repo),
    )
    # Make sure a leftover DISPLAY cannot pop a window if someone re-adds viz.
    env.setdefault("QT_QPA_PLATFORM", "offscreen")

    cmd = [
        args.argos,
        "-c",
        str(work_xml),
        "-z",  # ignore <visualization>
        "-n",  # no color, cleaner logs
    ]
    if args.dry_run:
        return job, f"dry-run: {' '.join(cmd)}"

    start = time.perf_counter()
    try:
        completed = subprocess.run(
            cmd,
            cwd=str(Path(args.repo)),
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=args.timeout_seconds if args.timeout_seconds > 0 else None,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
        log_path.write_text(output + "\n\n[runner] timed out\n")
        return job, f"TIMEOUT after {args.timeout_seconds}s (log: {log_path})"

    wall = time.perf_counter() - start
    output = completed.stdout or ""
    log_path.write_text(output)

    if completed.returncode != 0:
        return job, f"argos3 exited {completed.returncode} (log: {log_path})"

    try:
        resources, sim_time = parse_output(output)
    except ValueError as exc:
        return job, f"{exc} (log: {log_path})"

    append_row(
        csv_path,
        {
            "variant": job.variant,
            "distribution": job.distribution,
            "arena": job.arena,
            "seed": job.seed,
            "resources_collected": int(round(resources)),
            "sim_time": f"{sim_time:.6f}",
            "wall_time": f"{wall:.3f}",
        },
        lock,
    )
    return job, (
        f"ok  resources={int(round(resources))}  "
        f"sim_time={sim_time:.1f}s  wall={wall:.1f}s"
    )


def build_jobs(
    variant: str,
    distributions: Iterable[str],
    arena: str,
    seeds: Iterable[int],
    done: set[tuple[str, str, int]],
) -> list[Job]:
    jobs = []
    for distribution in distributions:
        for seed in seeds:
            if (distribution, arena, seed) in done:
                continue
            jobs.append(
                Job(
                    variant=variant,
                    distribution=distribution,
                    arena=arena,
                    seed=seed,
                )
            )
    return jobs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run repeated ARGoS CPFA trials and append results to a CSV.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--variant", default="baseline_cpfa",
                        help="Name of this algorithm/variant; used in the CSV and output paths.")
    parser.add_argument("--controller-library", default=str(DEFAULT_CONTROLLER),
                        help="Path to the robot controller shared library (with or without .so).")
    parser.add_argument("--loop-library", default=str(DEFAULT_LOOP),
                        help="Path to the loop-function shared library (with or without .so).")
    parser.add_argument("--distributions", type=parse_distributions, default="all",
                        help="Comma-separated list: random,powerlaw,clustered — or 'all'.")
    parser.add_argument("--seeds", type=parse_seeds, default=parse_seeds("1-50"),
                        help="Seed list or range, e.g. 1-50 or 1-3,7.")
    parser.add_argument("--arena", default="10x10", choices=("10x10", "40x40"),
                        help="Arena size; selects the matching XML templates.")
    parser.add_argument("--workers", type=int, default=6,
                        help="Parallel ARGoS processes. 6 leaves headroom on an 8-core laptop.")
    parser.add_argument("--max-sim-seconds", type=int, default=720,
                        help="Simulated time cap in seconds (assignment default is 12 minutes).")
    parser.add_argument("--timeout-seconds", type=int, default=1800,
                        help="Wall-clock timeout per run. 0 disables the timeout.")
    parser.add_argument("--repo", default=str(DEFAULT_REPO),
                        help="CPFA-ARGoS repo root (used as the argos3 working directory).")
    parser.add_argument("--templates-dir", default=str(ROOT / "templates"))
    parser.add_argument("--results-dir", default=str(ROOT / "results"))
    parser.add_argument("--log-dir", default=str(ROOT / "logs"))
    parser.add_argument("--work-dir", default=str(ROOT / "work"))
    parser.add_argument("--csv", default=None,
                        help="Output CSV path. Defaults to results/<variant>.csv.")
    parser.add_argument("--argos", default=shutil.which("argos3") or "argos3")
    parser.add_argument("--dry-run", action="store_true",
                        help="Write XMLs and print commands without running argos3.")
    args = parser.parse_args(argv)

    if isinstance(args.distributions, str):
        args.distributions = parse_distributions(args.distributions)

    csv_path = Path(args.csv) if args.csv else Path(args.results_dir) / f"{args.variant}.csv"
    done = load_done(csv_path, args.variant) if not args.dry_run else set()
    jobs = build_jobs(args.variant, args.distributions, args.arena, args.seeds, done)

    skipped = (
        len(list(args.seeds)) * len(list(args.distributions)) - len(jobs)
    )
    print(
        f"variant={args.variant}  arena={args.arena}  "
        f"distributions={','.join(args.distributions)}  "
        f"seeds={args.seeds[0]}-{args.seeds[-1]} ({len(args.seeds)} unique)  "
        f"jobs={len(jobs)}  skipped_already_done={skipped}  "
        f"workers={args.workers}"
    )
    print(f"csv={csv_path}")
    print(f"controller={args.controller_library}")
    print(f"loop      ={args.loop_library}")

    if not jobs:
        print("Nothing to do.")
        return 0

    lock = threading.Lock()
    failures = 0
    # Keep worker count from exceeding the number of jobs.
    workers = max(1, min(args.workers, len(jobs)))

    def _run(job: Job) -> tuple[Job, str]:
        try:
            return run_job(job, args, csv_path, lock)
        except Exception as exc:  # noqa: BLE001 — surface unexpected errors per job
            return job, f"ERROR {type(exc).__name__}: {exc}"

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_run, job): job for job in jobs}
        for future in as_completed(futures):
            job, message = future.result()
            tag = f"{job.distribution} seed={job.seed}"
            print(f"[{tag}] {message}", flush=True)
            if not message.startswith("ok") and not message.startswith("dry-run"):
                failures += 1

    if failures:
        print(f"Finished with {failures} failed run(s). See {args.log_dir}/", file=sys.stderr)
        return 1
    print("All requested runs finished successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
