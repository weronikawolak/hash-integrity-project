import csv
import json
import os
import re
import subprocess
import time
from pathlib import Path

PROCESSES = [
    p for p in [1, 2, 4, 8]
    if p <= len(os.sched_getaffinity(0))
]

REPETITIONS = 5

DATASET = "datasets/benchmark"
OUTPUT = Path("results/mpi_raw.csv")
MANIFEST = Path("results/manifest_mpi_benchmark.json")
REFERENCE = Path("results/manifest_seq_benchmark.json")

with REFERENCE.open() as f:
    reference = json.load(f)

number = r"([0-9.eE+-]+)"

compute_pattern = re.compile(
    r"Czas obliczen:\s+" + number
)

total_pattern = re.compile(
    r"Czas calkowity:\s+" + number
)

def run_benchmark(processes):
    command = [
        "mpirun",
        "--use-hwthread-cpus",
        "--bind-to", "none",
        "-np", str(processes),
        "./build/hashcheck_mpi",
        "create",
        DATASET,
        str(MANIFEST),
    ]

    start = time.perf_counter()

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True,
    )

    wall_time = time.perf_counter() - start

    compute_match = compute_pattern.search(result.stdout)
    total_match = total_pattern.search(result.stdout)

    if not compute_match or not total_match:
        raise RuntimeError(result.stdout)

    with MANIFEST.open() as f:
        actual = json.load(f)

    if actual != reference:
        raise RuntimeError("Manifest MPI jest niepoprawny!")

    return (
        float(compute_match.group(1)),
        float(total_match.group(1)),
        wall_time,
    )

with OUTPUT.open("w", newline="") as f:
    writer = csv.writer(f)

    writer.writerow([
        "processes",
        "repetition",
        "compute_seconds",
        "total_seconds",
        "wall_seconds",
    ])

    for processes in PROCESSES:

        print(f"MPI: {processes} processes - warm-up", flush=True)
        run_benchmark(processes)

        for repetition in range(1, REPETITIONS + 1):

            compute, total, wall = run_benchmark(processes)

            writer.writerow([
                processes,
                repetition,
                compute,
                total,
                wall,
            ])

            f.flush()

            print(
                f"MPI: p={processes} "
                f"run={repetition}/{REPETITIONS} "
                f"compute={compute:.4f}s "
                f"total={total:.4f}s "
                f"wall={wall:.4f}s",
                flush=True,
            )

print(f"Zapisano: {OUTPUT}")
