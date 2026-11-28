import csv
import statistics
from collections import defaultdict
from pathlib import Path

INPUT = Path("results/openmp_raw.csv")
OUTPUT = Path("results/openmp_summary.csv")

FILES = 2210
MIB = 646.92

data = defaultdict(list)

with open(INPUT, newline="") as f:
    reader = csv.DictReader(f)

    for row in reader:
        key = (
            row["schedule"],
            int(row["threads"]),
        )

        data[key].append(
            float(row["compute_seconds"])
        )

summary = {}

for key, times in data.items():
    summary[key] = {
        "median": statistics.median(times),
        "min": min(times),
        "max": max(times),
    }

rows = []

for schedule in ["static", "dynamic"]:

    baseline = summary[
        (schedule, 1)
    ]["median"]

    for threads in [1, 2, 4, 8]:

        values = summary[
            (schedule, threads)
        ]

        median = values["median"]

        speedup = baseline / median
        efficiency = speedup / threads

        files_per_second = FILES / median
        mib_per_second = MIB / median

        rows.append({
            "schedule": schedule,
            "threads": threads,
            "median_seconds": median,
            "min_seconds": values["min"],
            "max_seconds": values["max"],
            "speedup": speedup,
            "efficiency": efficiency,
            "files_per_second": files_per_second,
            "mib_per_second": mib_per_second,
        })

with open(OUTPUT, "w", newline="") as f:

    fields = [
        "schedule",
        "threads",
        "median_seconds",
        "min_seconds",
        "max_seconds",
        "speedup",
        "efficiency",
        "files_per_second",
        "mib_per_second",
    ]

    writer = csv.DictWriter(
        f,
        fieldnames=fields
    )

    writer.writeheader()
    writer.writerows(rows)

print()
print("=== OPENMP SUMMARY ===")
print()

for row in rows:

    print(
        f"{row['schedule']:7s} "
        f"T={row['threads']} "
        f"time={row['median_seconds']:.4f}s "
        f"S={row['speedup']:.3f} "
        f"E={row['efficiency']:.3f} "
        f"files/s={row['files_per_second']:.1f} "
        f"MiB/s={row['mib_per_second']:.1f}"
    )

print()
print(f"Zapisano: {OUTPUT}")
