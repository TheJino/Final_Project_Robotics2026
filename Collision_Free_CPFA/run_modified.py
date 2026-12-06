import subprocess
import csv
import re
from pathlib import Path

distributions = ["Random", "Clustered", "Powerlaw"]
runs = 50

output = Path("results/modified_v5")
output.mkdir(parents=True, exist_ok=True)

with open(output / "modified_results.csv", "x", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(["Distribution", "Seed", "Score", "Time"])

    for distribution in distributions:

        original = Path(
            f"experiments/Baseline_{distribution}.xml"
        ).read_text()

        for seed in range(1, runs + 1):

            config = re.sub(
                r'random_seed="[^"]+"',
                f'random_seed="{seed}"',
                original
            )

            temp = Path("experiments/Modified_Temp.xml")
            temp.write_text(config)

            result = subprocess.run(
                ["argos3", "-c", str(temp)],
                capture_output=True,
                text=True
            )

            log = result.stdout + "\n" + result.stderr

            log = re.sub(r'\x1b\[[0-9;]*m', '', log)

            (output / f"{distribution}_{seed}.log").write_text(log)

            scores = re.findall(
                r'^\s*(\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?),\s*(\d+)\s*$',
                log, re.MULTILINE
            )

            radius = re.search(r'NestRadius=([\d.]+)', log)
            robots = re.search(r'Number of robots=(\d+)', log)

            if (result.returncode != 0
                or len(scores) != 1
                or not radius
                or abs(float(radius.group(1)) - 0.25) > 0.00001
                or not robots
                or int(robots.group(1)) != 24
                or "Max trials exceeded" in log):

                raise RuntimeError(
                    f"Invalid simulation: {distribution}, seed {seed}"
                )

            score, duration, actual_seed = scores[0]

            if (int(actual_seed) != seed
                or not 0 <= float(score) <= 256
                or not 0 <= float(duration) <= 720.1):

                raise RuntimeError("Invalid simulation results")

            writer.writerow([
                distribution, seed, float(score), float(duration)
            ])

            file.flush()

            print(
                f"{distribution} | Run {seed}/{runs} "
                f"| Score: {score}", flush=True
            )

print("All 150 modified experiments completed.")


