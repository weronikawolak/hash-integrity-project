import csv
import re
import subprocess
import time
import statistics
import random
from collections import defaultdict

CONFIGS = [
    ("sequential", []),
    ("openmp_static", [
        "--workers", "8",
        "--schedule", "static"
    ]),
    ("openmp_dynamic", [
        "--workers", "8",
        "--schedule", "dynamic"
    ]),
    ("mpi", ["--workers", "4"]),
    ("opencl", [
        "--batch", "128",
        "--local", "32",
        "--grouping", "original"
    ]),
]

FIELDS = [
    "implementation",
    "repetition",
    "manifest_seconds",
    "compare_seconds",
    "verify_seconds",
    "wall_seconds",
    "correctness",
]

def extract(output, label):
    match = re.search(
        re.escape(label) + r":\s*([0-9.]+)",
        output
    )

    if not match:
        raise RuntimeError("Brak pola: " + label)

    return float(match.group(1))

def run(name, options, repetition):

    implementation = (
        "openmp"
        if name.startswith("openmp")
        else name
    )

    start = time.perf_counter()

    result = subprocess.run(
        [
            "python3",
            "scripts/verify_parallel.py",
            implementation,
            "datasets/benchmark",
            "results/manifest_seq_benchmark.json",
            *options,
        ],
        capture_output=True,
        text=True
    )

    wall = time.perf_counter() - start

    if result.returncode != 0:
        raise RuntimeError(
            result.stdout + result.stderr
        )

    output = result.stdout

    expected = {
        "OK": 2210,
        "Modified": 0,
        "Missing": 0,
        "New": 0,
    }

    for label, value in expected.items():
        if extract(output, label) != value:
            raise RuntimeError(
                "Niepoprawny wynik weryfikacji"
            )

    return {
        "implementation": name,
        "repetition": repetition,
        "manifest_seconds":
            extract(output, "Czas manifestu"),
        "compare_seconds":
            extract(output, "Czas porownania"),
        "verify_seconds":
            extract(output, "Czas weryfikacji"),
        "wall_seconds": wall,
        "correctness": "PASS",
    }

with open(
    "results/verify_raw.csv",
    "x",
    newline=""
) as f:

    writer = csv.DictWriter(
        f, fieldnames=FIELDS
    )

    writer.writeheader()

    for name, options in CONFIGS:

        print(
            f"Warm-up: {name}",
            flush=True
        )

        run(name, options, 0)

    for repetition in range(1, 6):

        order = CONFIGS.copy()
        random.Random(42 + repetition).shuffle(order)

        for name, options in order:

            row = run(
                name, options, repetition
            )

            writer.writerow(row)
            f.flush()

            print(
                f"{name} | "
                f"run={repetition}/5 | "
                f"time={row['wall_seconds']:.6f}s "
                f"| PASS",
                flush=True
            )

print("Zapisano results/verify_raw.csv")
