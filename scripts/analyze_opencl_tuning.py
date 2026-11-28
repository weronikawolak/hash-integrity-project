import csv
import statistics
from collections import defaultdict

data = defaultdict(list)

with open("results/opencl_tuning_raw.csv") as f:

    for row in csv.DictReader(f):

        key = (
            int(row["batch_mib"]),
            int(row["local_size"]),
            row["grouping"],
        )

        data[key].append(row)

summary = []

for (batch, local, grouping), rows in data.items():

    if len(rows) != 5:
        raise RuntimeError("Niekompletna konfiguracja")

    if any(r["correctness"] != "PASS" for r in rows):
        raise RuntimeError("Blad poprawnosci")

    total = [
        float(r["total_seconds"]) for r in rows
    ]

    median = statistics.median(total)

    result = {
        "batch_mib": batch,
        "local_size": local,
        "grouping": grouping,
        "median_total_seconds": median,
        "min_total_seconds": min(total),
        "max_total_seconds": max(total),
        "median_kernel_seconds": statistics.median(
            float(r["kernel_seconds"]) for r in rows
        ),
        "median_grouping_seconds": statistics.median(
            float(r["grouping_seconds"]) for r in rows
        ),
        "median_packing_seconds": statistics.median(
            float(r["packing_seconds"]) for r in rows
        ),
        "files_per_second":
            int(rows[0]["files"]) / median,
        "mib_per_second":
            int(rows[0]["bytes"]) / 1024**2 / median,
    }

    summary.append(result)

summary.sort(key=lambda r: r["median_total_seconds"])

with open(
    "results/opencl_tuning_summary.csv",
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
        f"Batch={row['batch_mib']:3d} MiB "
        f"Local={row['local_size']:3d} "
        f"{row['grouping']:8s} "
        f"total={row['median_total_seconds']:.6f}s "
        f"kernel={row['median_kernel_seconds']:.6f}s "
        f"MiB/s={row['mib_per_second']:.2f}"
    )

print("\nNajlepsza konfiguracja dla SMALL:")
print(summary[0])
