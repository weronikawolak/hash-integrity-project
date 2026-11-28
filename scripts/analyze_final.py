import csv
import statistics
from collections import defaultdict

data = defaultdict(list)

with open("results/final_raw.csv") as f:
    for row in csv.DictReader(f):

        key = (
            row["dataset"],
            row["implementation"],
            int(row["workers"]),
            int(row["batch_mib"]),
            int(row["local_size"]),
            row["grouping"],
        )

        data[key].append(row)

assert len(data) == 58
assert sum(map(len, data.values())) == 290

for key, rows in data.items():

    assert len(rows) == 5, key

    assert all(
        r["correctness"] == "PASS"
        for r in rows
    ), key

    assert sorted(
        int(r["repetition"]) for r in rows
    ) == [1, 2, 3, 4, 5], key

def median(rows, field):
    return statistics.median(
        float(r[field]) for r in rows
    )

baselines = {}

for key, rows in data.items():

    dataset, impl, workers, batch, local, grouping = key

    if impl == "sequential":
        baselines[dataset] = median(
            rows, "wall_seconds"
        )

summary = []

for key, rows in data.items():

    dataset, impl, workers, batch, local, grouping = key

    times = [
        float(r["wall_seconds"]) for r in rows
    ]

    t = statistics.median(times)

    files = int(rows[0]["files"])
    size = int(rows[0]["bytes"])

    speedup = (
        baselines[dataset] / t
        if dataset in baselines
        else ""
    )

    efficiency = (
        speedup / workers
        if workers > 0 and speedup != ""
        else ""
    )

    result = {
        "dataset": dataset,
        "implementation": impl,
        "workers": workers,
        "batch_mib": batch,
        "local_size": local,
        "grouping": grouping,
        "repetitions": len(rows),
        "median_seconds": t,
        "min_seconds": min(times),
        "max_seconds": max(times),
        "stddev_seconds": statistics.stdev(times),
        "speedup": speedup,
        "efficiency": efficiency,
        "files_per_second": files / t,
        "mib_per_second": size / 1024**2 / t,
        "gb_per_second": size / 10**9 / t,
        "correctness": "PASS",
    }

    for field in [
        "grouping_seconds",
        "packing_seconds",
        "upload_seconds",
        "kernel_seconds",
        "download_seconds",
        "processing_seconds",
        "gpu_total_seconds",
    ]:

        result["median_" + field] = (
            median(rows, field)
            if impl == "opencl"
            else ""
        )

    summary.append(result)

summary.sort(
    key=lambda r: (
        r["dataset"],
        r["implementation"],
        r["workers"],
        r["grouping"],
    )
)

with open(
    "results/final_summary.csv",
    "w",
    newline=""
) as f:

    writer = csv.DictWriter(
        f, fieldnames=list(summary[0])
    )

    writer.writeheader()
    writer.writerows(summary)

for dataset in [
    "small", "medium", "large", "mixed", "shuffled"
]:

    print(f"\n=== {dataset.upper()} ===")

    selected = [
        r for r in summary
        if r["dataset"] == dataset
    ]

    selected.sort(
        key=lambda r: r["median_seconds"]
    )

    for r in selected:

        print(
            f"{r['implementation']:12s} "
            f"p={r['workers']} "
            f"{r['grouping']:8s} "
            f"time={r['median_seconds']:.6f}s "
            f"MiB/s={r['mib_per_second']:.2f} "
            f"PASS"
        )

shuffled = {
    r["grouping"]: r
    for r in summary
    if r["dataset"] == "shuffled"
}

original = shuffled["original"]["median_seconds"]
grouped = shuffled["grouped"]["median_seconds"]

print("\n=== GROUPING ANALYSIS ===")
print(f"Original: {original:.6f}s")
print(f"Grouped: {grouped:.6f}s")
print(f"Speedup: {original / grouped:.4f}")
print(f"Reduction: {(1 - grouped / original) * 100:.2f}%")

print("\nValidation: 290/290 PASS")
print("Zapisano results/final_summary.csv")
