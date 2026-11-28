import csv
import statistics
from collections import defaultdict

data = defaultdict(list)

with open("results/verify_raw.csv") as f:
    for row in csv.DictReader(f):
        data[row["implementation"]].append(row)

assert len(data) == 5

for name, rows in data.items():
    assert len(rows) == 5
    assert all(
        r["correctness"] == "PASS"
        for r in rows
    )

baseline = statistics.median(
    float(r["wall_seconds"])
    for r in data["sequential"]
)

summary = []

for name, rows in data.items():

    times = [
        float(r["wall_seconds"])
        for r in rows
    ]

    median = statistics.median(times)

    summary.append({
        "implementation": name,
        "median_seconds": median,
        "min_seconds": min(times),
        "max_seconds": max(times),
        "stddev_seconds": statistics.stdev(times),
        "median_manifest_seconds": statistics.median(
            float(r["manifest_seconds"])
            for r in rows
        ),
        "median_compare_seconds": statistics.median(
            float(r["compare_seconds"])
            for r in rows
        ),
        "speedup": baseline / median,
        "files_per_second": 2210 / median,
        "correctness": "PASS",
    })

summary.sort(
    key=lambda r: r["median_seconds"]
)

with open(
    "results/verify_summary.csv",
    "w",
    newline=""
) as f:

    writer = csv.DictWriter(
        f, fieldnames=list(summary[0])
    )

    writer.writeheader()
    writer.writerows(summary)

for row in summary:

    print(
        f"{row['implementation']:16s} "
        f"time={row['median_seconds']:.6f}s "
        f"speedup={row['speedup']:.3f} "
        f"PASS"
    )

print("Zapisano results/verify_summary.csv")
