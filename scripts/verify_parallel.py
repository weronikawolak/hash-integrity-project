import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path

parser = argparse.ArgumentParser()

parser.add_argument(
    "implementation",
    choices=["sequential", "openmp", "mpi", "opencl"]
)

parser.add_argument("directory")
parser.add_argument("reference")

parser.add_argument("--workers", type=int, default=8)

parser.add_argument(
    "--schedule",
    choices=["static", "dynamic"],
    default="dynamic"
)

parser.add_argument("--batch", type=int, default=128)
parser.add_argument("--local", type=int, default=32)

parser.add_argument(
    "--grouping",
    choices=["original", "grouped"],
    default="original"
)

args = parser.parse_args()

if min(args.workers, args.batch, args.local) < 1:
    parser.error("Parametry musza byc dodatnie")

def load_manifest(path):
    with open(path) as f:
        entries = json.load(f)["files"]

    result = {}

    for entry in entries:
        name = entry["path"]

        if name in result:
            raise ValueError("Powtorzona sciezka: " + name)

        result[name] = (
            entry["size"],
            entry["sha256"]
        )

    return result

total_start = time.perf_counter()

reference = load_manifest(args.reference)

with tempfile.TemporaryDirectory() as tmp:

    current_path = Path(tmp) / "current.json"

    common = [
        "create",
        args.directory,
        str(current_path)
    ]

    if args.implementation == "sequential":

        command = [
            "./build/hashcheck",
            *common
        ]

    elif args.implementation == "openmp":

        command = [
            "./build/hashcheck_omp",
            *common,
            str(args.workers),
            args.schedule
        ]

    elif args.implementation == "mpi":

        command = [
            "mpirun",
            "--use-hwthread-cpus",
            "--bind-to", "none",
            "-np", str(args.workers),
            "./build/hashcheck_mpi",
            *common
        ]

    else:

        command = [
            "./build/hashcheck_opencl",
            *common,
            str(args.batch),
            str(args.local),
            args.grouping
        ]

    start = time.perf_counter()

    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    manifest_time = time.perf_counter() - start

    if result.returncode != 0:
        raise RuntimeError(
            result.stdout + result.stderr
        )

    current = load_manifest(current_path)

    compare_start = time.perf_counter()

    counts = {
        "OK": 0,
        "MODIFIED": 0,
        "MISSING": 0,
        "NEW": 0
    }

    for name in sorted(reference):

        if name not in current:
            status = "MISSING"

        elif reference[name] != current[name]:
            status = "MODIFIED"

        else:
            status = "OK"

        counts[status] += 1

        print(f"[{status}] {name}")

    for name in sorted(current.keys() - reference.keys()):

        counts["NEW"] += 1

        print(f"[NEW] {name}")

    compare_time = time.perf_counter() - compare_start

total_time = time.perf_counter() - total_start

print("\n=== PODSUMOWANIE ===")

print(f"OK:        {counts['OK']}")
print(f"Modified:  {counts['MODIFIED']}")
print(f"Missing:   {counts['MISSING']}")
print(f"New:       {counts['NEW']}")

print(f"\nImplementation: {args.implementation}")
print(f"Czas manifestu: {manifest_time:.6f} s")
print(f"Czas porownania: {compare_time:.6f} s")
print(f"Czas weryfikacji: {total_time:.6f} s")

differences = (
    counts["MODIFIED"] +
    counts["MISSING"] +
    counts["NEW"]
)

raise SystemExit(2 if differences else 0)
