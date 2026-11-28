import csv
import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from pathlib import Path

OUT = Path("results/plots")
OUT.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.size": 11,
    "figure.dpi": 150,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.alpha": 0.25,
})

def load(name):
    with open("results/" + name) as f:
        return list(csv.DictReader(f))

def save(fig, name):
    fig.tight_layout()

    fig.savefig(
        OUT / (name + ".png"),
        dpi=300,
        bbox_inches="tight"
    )

    fig.savefig(
        OUT / (name + ".pdf"),
        bbox_inches="tight"
    )

    plt.close(fig)
    print("Zapisano:", name)

data = load("final_summary.csv")
verify = load("verify_summary.csv")
tuning = load("opencl_tuning_summary.csv")

datasets = ["small", "medium", "large", "mixed"]

implementations = [
    ("sequential", 1, "Sequential"),
    ("omp_static", 8, "OpenMP static"),
    ("omp_dynamic", 8, "OpenMP dynamic"),
    ("mpi", 4, "MPI (4)"),
    ("opencl", 0, "OpenCL"),
]

colors = [
    "#64748b",
    "#2563eb",
    "#0d9488",
    "#d97706",
    "#9333ea"
]

def find(dataset, implementation, workers):
    return next(
        r for r in data
        if r["dataset"] == dataset
        and r["implementation"] == implementation
        and int(r["workers"]) == workers
    )

# 1. Total execution time

fig, ax = plt.subplots(figsize=(10, 5.5))

x = np.arange(len(datasets))
width = 0.15

for i, (impl, workers, label) in enumerate(implementations):

    values = [
        float(find(d, impl, workers)["median_seconds"])
        for d in datasets
    ]

    ax.bar(
        x + (i - 2) * width,
        values,
        width,
        label=label,
        color=colors[i]
    )

ax.set_xticks(x, datasets)
ax.set_yscale("log")
ax.set_ylabel("Execution time [s]")
ax.set_title("Manifest generation time")
ax.legend()

save(fig, "01_execution_time")

# 2. Speedup

for dataset in datasets:

    fig, ax = plt.subplots(figsize=(8, 5))

    for i, (impl, label) in enumerate([
        ("omp_static", "OpenMP static"),
        ("omp_dynamic", "OpenMP dynamic"),
        ("mpi", "MPI")
    ]):

        workers = [1, 2, 4, 8]

        speedup = [
            float(find(dataset, impl, p)["speedup"])
            for p in workers
        ]

        ax.plot(
            workers,
            speedup,
            marker="o",
            linewidth=2,
            label=label,
            color=colors[i + 1]
        )

    ax.plot(
        workers,
        workers,
        "--",
        color="gray",
        label="Ideal speedup"
    )

    ax.set_xticks(workers)
    ax.set_xlabel("Threads / processes")
    ax.set_ylabel("Speedup")
    ax.set_title("Speedup - " + dataset)
    ax.legend()

    save(fig, "02_speedup_" + dataset)

# 3. Efficiency

fig, ax = plt.subplots(figsize=(8, 5))

for i, (impl, label) in enumerate([
    ("omp_static", "OpenMP static"),
    ("omp_dynamic", "OpenMP dynamic"),
    ("mpi", "MPI")
]):

    workers = [1, 2, 4, 8]

    values = [
        float(find("mixed", impl, p)["efficiency"]) * 100
        for p in workers
    ]

    ax.plot(
        workers,
        values,
        marker="o",
        linewidth=2,
        label=label,
        color=colors[i + 1]
    )

ax.set_xticks(workers)
ax.set_xlabel("Threads / processes")
ax.set_ylabel("Efficiency [%]")
ax.set_title("Parallel efficiency - mixed dataset")
ax.legend()

save(fig, "03_efficiency")

# 4. Throughput

fig, ax = plt.subplots(figsize=(10, 5.5))

for i, (impl, workers, label) in enumerate(implementations):

    values = [
        float(find(d, impl, workers)["mib_per_second"])
        for d in datasets
    ]

    ax.bar(
        x + (i - 2) * width,
        values,
        width,
        label=label,
        color=colors[i]
    )

ax.set_xticks(x, datasets)
ax.set_ylabel("Throughput [MiB/s]")
ax.set_title("Data processing throughput")
ax.legend()

save(fig, "04_throughput")

# 5. OpenCL grouping

grouping = {
    r["grouping"]: r
    for r in data
    if r["dataset"] == "shuffled"
}

fig, ax = plt.subplots(figsize=(7, 5))

values = [
    float(grouping[g]["median_seconds"])
    for g in ["original", "grouped"]
]

bars = ax.bar(
    ["Original", "Grouped"],
    values,
    color=["#64748b", "#0d9488"]
)

ax.bar_label(bars, fmt="%.2f s")
ax.set_ylim(0, max(values) * 1.2)
ax.set_ylabel("Execution time [s]")
ax.set_title("OpenCL file-size grouping")

save(fig, "05_grouping")

# 6. GPU work-group size

rows = sorted(
    [
        r for r in tuning
        if int(r["batch_mib"]) == 64
        and r["grouping"] == "original"
    ],
    key=lambda r: int(r["local_size"])
)

fig, ax = plt.subplots(figsize=(8, 5))

ax.plot(
    [int(r["local_size"]) for r in rows],
    [float(r["median_total_seconds"]) for r in rows],
    marker="o",
    label="Total time",
    color="#2563eb"
)

ax.plot(
    [int(r["local_size"]) for r in rows],
    [float(r["median_kernel_seconds"]) for r in rows],
    marker="s",
    label="Kernel time",
    color="#0d9488"
)

ax.set_xlabel("Local work-group size")
ax.set_ylabel("Time [s]")
ax.set_title("Impact of OpenCL work-group size")
ax.legend()

save(fig, "06_opencl_local_size")

# 7. GPU batch size

rows = sorted(
    [
        r for r in tuning
        if int(r["local_size"]) == 32
        and r["grouping"] == "original"
    ],
    key=lambda r: int(r["batch_mib"])
)

fig, ax = plt.subplots(figsize=(8, 5))

ax.plot(
    [int(r["batch_mib"]) for r in rows],
    [float(r["median_total_seconds"]) for r in rows],
    marker="o",
    label="Total time",
    color="#2563eb"
)

ax.plot(
    [int(r["batch_mib"]) for r in rows],
    [float(r["median_kernel_seconds"]) for r in rows],
    marker="s",
    label="Kernel time",
    color="#0d9488"
)

ax.set_xlabel("Batch size [MiB]")
ax.set_ylabel("Time [s]")
ax.set_title("Impact of OpenCL batch size")
ax.legend()

save(fig, "07_opencl_batch_size")

# 8. Full verification time

verify.sort(
    key=lambda r: float(r["median_seconds"])
)

fig, ax = plt.subplots(figsize=(9, 5))

names = [
    r["implementation"]
    for r in verify
]

values = [
    float(r["median_seconds"])
    for r in verify
]

bars = ax.barh(
    names,
    values,
    color="#0d9488"
)

ax.bar_label(bars, fmt="%.3f s")
ax.set_xscale("log")
ax.set_xlim(min(values) / 2, max(values) * 2)
ax.set_xlabel("Verification time [s]")
ax.set_title("Full integrity verification")
ax.invert_yaxis()

save(fig, "08_verification_time")

print("Wszystkie wykresy zostaly zapisane.")
