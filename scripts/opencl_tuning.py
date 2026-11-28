import csv
import json
import re
import subprocess
import time
from pathlib import Path

DATASET = "datasets/benchmark/small"
REFERENCE = Path("results/reference_small.json")
MANIFEST = Path("results/opencl_tuning_manifest.json")
OUTPUT = Path("results/opencl_tuning_raw.csv")

REPETITIONS = 5

configurations = []

for local in [8, 16, 32, 64, 128]:
    configurations.append((64, local, "original"))

for batch in [16, 32, 128]:
    configurations.append((batch, 32, "original"))

configurations.append((64, 32, "grouped"))

reference = json.loads(REFERENCE.read_text())

def extract(output, label):
    match = re.search(
        re.escape(label) + r":\s*([0-9.eE+-]+)",
        output
    )

    if not match:
        raise RuntimeError(f"Brak pola: {label}")

    return float(match.group(1))

def run(batch, local, grouping):

    start = time.perf_counter()

    result = subprocess.run(
        [
            "./build/hashcheck_opencl",
            "create",
            DATASET,
            str(MANIFEST),
            str(batch),
            str(local),
            grouping,
        ],
        capture_output=True,
        text=True
    )

    wall = time.perf_counter() - start

    if result.returncode != 0:
        raise RuntimeError(result.stderr)

    if json.loads(MANIFEST.read_text()) != reference:
        raise RuntimeError("Niepoprawny manifest!")

    output = result.stdout

    return {
        "files": int(extract(output, "Pliki")),
        "bytes": int(extract(output, "Bajty")),
        "batches": int(extract(output, "Batche")),
        "grouping_seconds": extract(output, "Czas grupowania"),
        "packing_seconds": extract(output, "Czas pakowania"),
        "upload_seconds": extract(output, "Czas upload"),
        "kernel_seconds": extract(output, "Czas kernela"),
        "download_seconds": extract(output, "Czas download"),
        "processing_seconds": extract(output, "Czas przetwarzania"),
        "total_seconds": extract(output, "Czas calkowity"),
        "wall_seconds": wall,
        "correctness": "PASS",
    }

fields = [
    "batch_mib",
    "local_size",
    "grouping",
    "repetition",
    "files",
    "bytes",
    "batches",
    "grouping_seconds",
    "packing_seconds",
    "upload_seconds",
    "kernel_seconds",
    "download_seconds",
    "processing_seconds",
    "total_seconds",
    "wall_seconds",
    "correctness",
]

with OUTPUT.open("w", newline="") as f:

    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()

    for batch, local, grouping in configurations:

        print(
            f"\nBatch={batch} MiB "
            f"local={local} "
            f"grouping={grouping} - warm-up",
            flush=True
        )

        run(batch, local, grouping)

        for repetition in range(1, REPETITIONS + 1):

            values = run(batch, local, grouping)

            writer.writerow({
                "batch_mib": batch,
                "local_size": local,
                "grouping": grouping,
                "repetition": repetition,
                **values,
            })

            f.flush()

            print(
                f"Run={repetition}/5 "
                f"kernel={values['kernel_seconds']:.6f}s "
                f"total={values['total_seconds']:.6f}s "
                f"PASS",
                flush=True
            )

print(f"\nZapisano: {OUTPUT}")
