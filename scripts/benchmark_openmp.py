import csv
import re
import subprocess
from pathlib import Path

THREADS = [1, 2, 4, 8]
SCHEDULES = ["static", "dynamic"]
REPETITIONS = 5

DATASET = "datasets/benchmark"
OUTPUT_DIR = Path("results")
CSV_PATH = OUTPUT_DIR / "openmp_raw.csv"

OUTPUT_DIR.mkdir(exist_ok=True)

pattern_compute = re.compile(
    r"Czas obliczen:\s+([0-9.]+)\s+s"
)

pattern_total = re.compile(
    r"Czas calkowity:\s+([0-9.]+)\s+s"
)

rows = []

print("=== OPENMP BENCHMARK ===")
print()

for schedule in SCHEDULES:
    for threads in THREADS:
        for repetition in range(1, REPETITIONS + 1):

            manifest = (
                OUTPUT_DIR
                / f"benchmark_{schedule}_{threads}.json"
            )

            command = [
                "./build/hashcheck_omp",
                "create",
                DATASET,
                str(manifest),
                str(threads),
                schedule,
            ]

            print(
                f"{schedule:7s} "
                f"threads={threads} "
                f"run={repetition}/{REPETITIONS}"
            )

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=True,
            )

            compute_match = pattern_compute.search(
                result.stdout
            )

            total_match = pattern_total.search(
                result.stdout
            )

            if not compute_match or not total_match:
                raise RuntimeError(
                    "Nie udalo sie odczytac czasu:\n"
                    + result.stdout
                )

            compute_time = float(
                compute_match.group(1)
            )

            total_time = float(
                total_match.group(1)
            )

            rows.append({
                "schedule": schedule,
                "threads": threads,
                "repetition": repetition,
                "compute_seconds": compute_time,
                "total_seconds": total_time,
            })

with open(CSV_PATH, "w", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "schedule",
            "threads",
            "repetition",
            "compute_seconds",
            "total_seconds",
        ],
    )

    writer.writeheader()
    writer.writerows(rows)

print()
print(f"Zapisano: {CSV_PATH}")
print(f"Liczba pomiarow: {len(rows)}")
