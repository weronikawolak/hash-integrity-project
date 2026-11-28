import csv
import json
import re
import subprocess
import time
import random
import hashlib
from pathlib import Path

RESULTS = Path("results")
OUTPUT = RESULTS / "final_raw.csv"
MANIFEST = RESULTS / "final_temp_manifest.json"

REPETITIONS = 5

DATASETS = {
    "small": "datasets/benchmark/small",
    "medium": "datasets/benchmark/medium",
    "large": "datasets/benchmark/large",
    "mixed": "datasets/benchmark",
    "shuffled": "datasets/shuffled",
}

REFERENCES = {
    "small": "results/reference_small.json",
    "medium": "results/reference_medium.json",
    "large": "results/reference_large.json",
    "mixed": "results/manifest_seq_benchmark.json",
    "shuffled": "results/reference_shuffled.json",
}

GPU_FIELDS = {
    "grouping_seconds": "Czas grupowania",
    "packing_seconds": "Czas pakowania",
    "upload_seconds": "Czas upload",
    "kernel_seconds": "Czas kernela",
    "download_seconds": "Czas download",
    "processing_seconds": "Czas przetwarzania",
    "gpu_total_seconds": "Czas calkowity",
}

FIELDS = [
    "dataset",
    "implementation",
    "workers",
    "batch_mib",
    "local_size",
    "grouping",
    "repetition",
    "files",
    "bytes",
    "wall_seconds",
    "files_per_second",
    "mib_per_second",
    "gb_per_second",
    *GPU_FIELDS.keys(),
    "correctness",
]

def extract(output, label):
    match = re.search(
        re.escape(label) + r":\s*([0-9.eE+-]+)",
        output
    )

    if not match:
        raise RuntimeError(f"Brak pola: {label}")

    return float(match.group(1))

def configurations(dataset):

    configs = [
        ("sequential", 1, 0, 0, "")
    ]

    for workers in [1, 2, 4, 8]:

        configs.extend([
            ("omp_static", workers, 0, 0, ""),
            ("omp_dynamic", workers, 0, 0, ""),
            ("mpi", workers, 0, 0, ""),
        ])

    configs.append(
        ("opencl", 0, 128, 32, "original")
    )

    if dataset == "shuffled":
        configs = [
            ("opencl", 0, 128, 32, "original"),
            ("opencl", 0, 128, 32, "grouped"),
        ]

    return configs

def command_for(dataset, config):

    implementation, workers, batch, local, grouping = config

    args = [
        "create",
        DATASETS[dataset],
        str(MANIFEST),
    ]

    if implementation == "sequential":
        return ["./build/hashcheck", *args]

    if implementation.startswith("omp_"):
        return [
            "./build/hashcheck_omp",
            *args,
            str(workers),
            implementation.removeprefix("omp_"),
        ]

    if implementation == "mpi":
        return [
            "mpirun",
            "--use-hwthread-cpus",
            "--bind-to", "none",
            "-np", str(workers),
            "./build/hashcheck_mpi",
            *args,
        ]

    return [
        "./build/hashcheck_opencl",
        *args,
        str(batch),
        str(local),
        grouping,
    ]

def run(dataset, config, reference, repetition):

    implementation, workers, batch, local, grouping = config

    MANIFEST.unlink(missing_ok=True)

    start = time.perf_counter()

    result = subprocess.run(
        command_for(dataset, config),
        capture_output=True,
        text=True,
    )

    wall = time.perf_counter() - start

    if result.returncode != 0:
        raise RuntimeError(
            result.stdout + "\n" + result.stderr
        )

    actual = json.loads(MANIFEST.read_text())

    if actual != reference:
        raise RuntimeError("Niezgodny manifest!")

    files = len(reference["files"])
    size = sum(e["size"] for e in reference["files"])

    row = {
        "dataset": dataset,
        "implementation": implementation,
        "workers": workers,
        "batch_mib": batch,
        "local_size": local,
        "grouping": grouping,
        "repetition": repetition,
        "files": files,
        "bytes": size,
        "wall_seconds": wall,
        "files_per_second": files / wall,
        "mib_per_second": size / 1024**2 / wall,
        "gb_per_second": size / 10**9 / wall,
        "correctness": "PASS",
    }

    if implementation == "opencl":
        for field, label in GPU_FIELDS.items():
            row[field] = extract(result.stdout, label)

    return row

kernel = Path("src/opencl/sha256.cl").read_bytes()

print(
    "Kernel SHA256:",
    hashlib.sha256(kernel).hexdigest(),
    flush=True
)

if OUTPUT.exists():
    raise RuntimeError(
        "final_raw.csv juz istnieje. "
        "Zachowaj poprzednie wyniki przed ponownym testem."
    )

with OUTPUT.open("w", newline="") as f:

    writer = csv.DictWriter(f, fieldnames=FIELDS)
    writer.writeheader()

    for dataset in DATASETS:

        reference = json.loads(
            Path(REFERENCES[dataset]).read_text()
        )

        configs = configurations(dataset)

        print(f"\n=== {dataset.upper()} ===", flush=True)

        for config in configs:

            print(f"Warm-up: {config}", flush=True)
            run(dataset, config, reference, 0)

        for repetition in range(1, REPETITIONS + 1):

            order = configs.copy()
            random.Random(42 + repetition).shuffle(order)

            for config in order:

                row = run(
                    dataset,
                    config,
                    reference,
                    repetition
                )

                writer.writerow(row)
                f.flush()

                print(
                    f"{dataset} | {config} | "
                    f"run={repetition}/5 | "
                    f"time={row['wall_seconds']:.6f}s | PASS",
                    flush=True
                )

print(f"\nZapisano: {OUTPUT}")
