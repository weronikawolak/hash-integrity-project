import os
import random
from pathlib import Path

source = Path("datasets/benchmark")
target = Path("datasets/shuffled")

target.mkdir(exist_ok=True)

files = sorted(
    p for p in source.rglob("*")
    if p.is_file()
)

random.Random(42).shuffle(files)

for i, path in enumerate(files):
    destination = target / f"file_{i:05d}.bin"

    if not destination.exists():
        os.link(path, destination)
    elif not os.path.samefile(path, destination):
        raise RuntimeError("Niezgodny plik docelowy")

print(f"Files: {len(files)}")
print(f"Bytes: {sum(p.stat().st_size for p in files)}")
