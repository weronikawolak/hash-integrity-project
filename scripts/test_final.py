import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

CONFIGS = {
    "sequential": ["./build/hashcheck"],
    "omp_static": ["./build/hashcheck_omp"],
    "omp_dynamic": ["./build/hashcheck_omp"],
    "mpi": [
        "mpirun",
        "--use-hwthread-cpus",
        "--bind-to", "none",
        "-np", "4",
        "./build/hashcheck_mpi"
    ],
    "opencl_original": ["./build/hashcheck_opencl"],
    "opencl_grouped": ["./build/hashcheck_opencl"],
}

passed = 0
failed = 0

def command_for(name, directory, output):

    command = CONFIGS[name] + [
        "create",
        str(directory),
        str(output)
    ]

    if name == "omp_static":
        command += ["8", "static"]

    elif name == "omp_dynamic":
        command += ["8", "dynamic"]

    elif name.startswith("opencl"):
        command += [
            "128",
            "32",
            name.removeprefix("opencl_")
        ]

    return command

def expected_manifest(directory):

    result = {}

    for path in directory.rglob("*"):

        if path.is_file():

            content = path.read_bytes()

            result[
                path.relative_to(directory).as_posix()
            ] = (
                len(content),
                hashlib.sha256(content).hexdigest()
            )

    return result

def load_manifest(path):

    entries = json.loads(path.read_text())["files"]

    if len(entries) != len({e["path"] for e in entries}):
        raise RuntimeError("Duplicate paths")

    return {
        e["path"]: (e["size"], e["sha256"])
        for e in entries
    }

with tempfile.TemporaryDirectory() as tmp:

    root = Path(tmp)

    empty_dir = root / "empty_directory"
    empty_dir.mkdir()

    empty_files = root / "empty_files"
    empty_files.mkdir()

    for i in range(5):
        (empty_files / f"empty_{i}.bin").touch()

    boundary = root / "boundary"
    boundary.mkdir()

    for size in [
        0, 1, 55, 56, 63, 64,
        65, 127, 128, 129, 1024,
        65535, 65536, 65537
    ]:

        content = bytes(
            i % 256 for i in range(size)
        )

        (boundary / f"file_{size}.bin").write_bytes(
            content
        )

    nested = root / "nested"
    nested.mkdir()

    sub = nested / "folder ze spacjami" / "podkatalog"
    sub.mkdir(parents=True)

    (sub / "zażółć gęślą.txt").write_text(
        "Test polskich znakow",
        encoding="utf-8"
    )

    (nested / "binary.bin").write_bytes(
        bytes(range(256)) * 16
    )

    (nested / "abc.txt").write_bytes(b"abc")

    cases = {
        "empty_directory": empty_dir,
        "empty_files": empty_files,
        "padding_boundaries": boundary,
        "nested_binary_unicode": nested,
    }

    for case, directory in cases.items():

        reference = expected_manifest(directory)

        for name in CONFIGS:

            output = root / "manifest.json"
            output.unlink(missing_ok=True)

            result = subprocess.run(
                command_for(name, directory, output),
                capture_output=True,
                text=True
            )

            try:

                correct = (
                    result.returncode == 0
                    and load_manifest(output) == reference
                )

            except Exception as e:

                print("Error:", e)
                correct = False

            print(
                f"{case:25s} | "
                f"{name:16s} | "
                f"{'PASS' if correct else 'FAIL'}"
            )

            if correct:
                passed += 1
            else:
                failed += 1
                print(result.stdout)
                print(result.stderr)

    print("\n=== SAME SIZE MODIFICATION ===")

    modified = root / "modified"
    modified.mkdir()

    file = modified / "test.txt"
    file.write_bytes(b"ABCD")

    reference_path = root / "reference.json"

    subprocess.run(
        command_for(
            "sequential",
            modified,
            reference_path
        ),
        check=True,
        capture_output=True
    )

    file.write_bytes(b"WXYZ")

    for implementation in [
        "sequential", "openmp", "mpi", "opencl"
    ]:

        result = subprocess.run(
            [
                "python3",
                "scripts/verify_parallel.py",
                implementation,
                str(modified),
                str(reference_path)
            ],
            capture_output=True,
            text=True
        )

        correct = (
            result.returncode == 2
            and "[MODIFIED] test.txt" in result.stdout
            and "Modified:  1" in result.stdout
        )

        print(
            f"{implementation:16s} | "
            f"{'PASS' if correct else 'FAIL'}"
        )

        if correct:
            passed += 1
        else:
            failed += 1
            print(result.stdout)
            print(result.stderr)

print("\n=== FINAL TEST SUMMARY ===")
print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total:  {passed + failed}")

raise SystemExit(1 if failed else 0)
