import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

with open("results/final_summary.csv") as f:
    data = list(csv.DictReader(f))

out = Path("results/plots")
out.mkdir(exist_ok=True)

configs = [
    ("sequential", 1, "Sequential"),
    ("omp_static", 8, "OpenMP static (8)"),
    ("omp_dynamic", 8, "OpenMP dynamic (8)"),
    ("mpi", 4, "MPI (4)"),
    ("opencl", 0, "OpenCL"),
]

for metric, ylabel, filename in [
    ("files_per_second", "Files/s", "09_files_per_second"),
    ("gb_per_second", "GB/s", "10_gb_per_second"),
]:
    fig, ax = plt.subplots(figsize=(10, 6))

    datasets = ["small", "large"]
    x = np.arange(len(datasets))
    width = 0.15

    for i, (impl, workers, label) in enumerate(configs):
        values = []

        for dataset in datasets:
            row = next(
                r for r in data
                if r["dataset"] == dataset
                and r["implementation"] == impl
                and int(r["workers"]) == workers
            )

            values.append(float(row[metric]))

        ax.bar(
            x + (i - 2) * width,
            values,
            width,
            label=label
        )

    ax.set_xticks(x, datasets)
    ax.set_yscale("log")
    ax.set_ylabel(ylabel)
    ax.set_title("Throughput: small vs large files")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)

    fig.tight_layout()

    for extension in ["png", "pdf"]:
        fig.savefig(
            out / f"{filename}.{extension}",
            dpi=300,
            bbox_inches="tight"
        )

    plt.close(fig)
    print("Zapisano:", filename)

grouped = next(
    r for r in data
    if r["dataset"] == "shuffled"
    and r["grouping"] == "grouped"
)

original = next(
    r for r in data
    if r["dataset"] == "shuffled"
    and r["grouping"] == "original"
)

fields = [
    ("median_grouping_seconds", "Grouping"),
    ("median_packing_seconds", "Packing"),
    ("median_upload_seconds", "Upload"),
    ("median_kernel_seconds", "Kernel"),
    ("median_download_seconds", "Download"),
]

fig, ax = plt.subplots(figsize=(10, 5))

x = np.arange(len(fields))

ax.bar(
    x - 0.2,
    [float(original[f]) for f, _ in fields],
    0.4,
    label="Original"
)

ax.bar(
    x + 0.2,
    [float(grouped[f]) for f, _ in fields],
    0.4,
    label="Grouped"
)

ax.set_xticks(x, [label for _, label in fields])
ax.set_yscale("symlog", linthresh=0.0001)
ax.set_ylabel("Time [s]")
ax.set_title("OpenCL grouping overhead and processing stages")
ax.legend()
ax.grid(axis="y", alpha=0.25)

fig.tight_layout()

for extension in ["png", "pdf"]:
    fig.savefig(
        out / f"11_grouping_overhead.{extension}",
        dpi=300,
        bbox_inches="tight"
    )

plt.close(fig)
print("Zapisano: 11_grouping_overhead")
