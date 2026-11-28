import csv
import json
import re
import subprocess
from pathlib import Path

datasets = ["small", "medium", "large"]

fields = [
    "dataset",
    "files",
    "bytes",
    "batches",
    "packing_seconds",
    "upload_seconds",
    "kernel_seconds",
    "download_seconds",
    "processing_seconds",
    "total_seconds",
    "files_per_second",
    "mib_per_second",
    "correctness",
]

def extract(output, label):
    pattern = (
        re.escape(label) +
        r":\s*([0-9.eE+-]+)"
    )

    match = re.search(pattern, output)

    if not match:
        raise RuntimeError(
            f"Brak pola: {label}"
        )

    return float(match.group(1))

with open(
    "results/opencl_dataset_initial.csv",
    "w",
    newline=""
) as f:

    writer = csv.DictWriter(
        f, fieldnames=fields
    )

    writer.writeheader()

    for dataset in datasets:

        print(
            f"\n=== {dataset.upper()} ===",
            flush=True
        )

        manifest = Path(
            f"results/opencl_{dataset}.json"
        )

        result = subprocess.run(
            [
                "./build/hashcheck_opencl",
                "create",
                f"datasets/benchmark/{dataset}",
                str(manifest),
                "64",
                "32",
                "original",
            ],
            capture_output=True,
            text=True,
            check=True,
        )

        output = result.stdout
        print(output, flush=True)

        actual = json.loads(
            manifest.read_text()
        )

        reference = json.loads(
            Path(
                f"results/reference_{dataset}.json"
            ).read_text()
        )

        if actual != reference:
            raise RuntimeError(
                f"Niepoprawny manifest: {dataset}"
            )

        files = int(extract(output, "Pliki"))
        size = int(extract(output, "Bajty"))
        total = extract(output, "Czas calkowity")

        writer.writerow({
            "dataset": dataset,
            "files": files,
            "bytes": size,
            "batches": int(extract(output, "Batche")),
            "packing_seconds":
                extract(output, "Czas pakowania"),
            "upload_seconds":
                extract(output, "Czas upload"),
            "kernel_seconds":
                extract(output, "Czas kernela"),
            "download_seconds":
                extract(output, "Czas download"),
            "processing_seconds":
                extract(output, "Czas przetwarzania"),
            "total_seconds": total,
            "files_per_second": files / total,
            "mib_per_second": size / 1024**2 / total,
            "correctness": "PASS",
        })

        f.flush()

        print("Manifest correctness: PASS")

print("\nZapisano results/opencl_dataset_initial.csv")
