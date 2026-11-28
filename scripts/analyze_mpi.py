import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

INPUT = Path("results/mpi_raw.csv")
OUTPUT = Path("results/mpi_summary.csv")

with open("results/manifest_seq_benchmark.json") as f:
    manifest = json.load(f)

FILES = len(manifest["files"])
BYTES = sum(e["size"] for e in manifest["files"])
MIB = BYTES / (1024 ** 2)

data = defaultdict(list)

with INPUT.open(newline="") as f:
    for row in csv.DictReader(f):
        data[int(row["processes"])].append(row)

if any(len(rows) != 5 for rows in data.values()):
    raise RuntimeError("Niekompletne pomiary")

baseline = statistics.median(
    float(row["compute_seconds"])
    for row in data[1]
)

fields = [
    "processes",
    "median_seconds",
    "min_seconds",
    "max_seconds",
    "median_total_seconds",
    "median_wall_seconds",
    "speedup",
    "efficiency",
    "files_per_second",
    "mib_per_second",
]

with OUTPUT.open("w", newline="") as f:

    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()

    for processes, records in sorted(data.items()):

        times = [
            float(row["compute_seconds"])
            for row in records
        ]

        median = statistics.median(times)
        speedup = baseline / median
        efficiency = speedup / processes

        row = {
            "processes": processes,
            "median_seconds": median,
            "min_seconds": min(times),
            "max_seconds": max(times),
            "median_total_seconds": statistics.median(
                float(r["total_seconds"]) for r in records
            ),
            "median_wall_seconds": statistics.median(
                float(r["wall_seconds"]) for r in records
            ),
            "speedup": speedup,
            "efficiency": efficiency,
            "files_per_second": FILES / median,
            "mib_per_second": MIB / median,
        }

        writer.writerow(row)

        print(
            f"P={processes} "
            f"time={median:.4f}s "
            f"S={speedup:.3f} "
            f"E={efficiency:.3f} "
            f"files/s={FILES / median:.1f} "
            f"MiB/s={MIB / median:.1f}"
        )

print(f"Zapisano: {OUTPUT}")
