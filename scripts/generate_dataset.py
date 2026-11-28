import os
import random
from pathlib import Path

BASE = Path("datasets/benchmark")

random.seed(42)

CONFIG = {
    "small": {
        "count": 2000,
        "min_size": 1024,
        "max_size": 64 * 1024,
    },
    "medium": {
        "count": 200,
        "min_size": 256 * 1024,
        "max_size": 2 * 1024 * 1024,
    },
    "large": {
        "count": 10,
        "min_size": 20 * 1024 * 1024,
        "max_size": 50 * 1024 * 1024,
    },
}

def create_file(path: Path, size: int):
    path.parent.mkdir(parents=True, exist_ok=True)

    remaining = size

    with open(path, "wb") as f:
        while remaining > 0:
            chunk_size = min(1024 * 1024, remaining)
            f.write(os.urandom(chunk_size))
            remaining -= chunk_size

def main():
    if BASE.exists():
        for root, dirs, files in os.walk(BASE, topdown=False):
            for name in files:
                os.remove(Path(root) / name)
            for name in dirs:
                os.rmdir(Path(root) / name)

    BASE.mkdir(parents=True, exist_ok=True)

    total_files = 0
    total_bytes = 0

    for category, cfg in CONFIG.items():
        print(f"Generating {category} files...")

        for i in range(cfg["count"]):
            size = random.randint(
                cfg["min_size"],
                cfg["max_size"]
            )

            path = BASE / category / f"{category}_{i:05d}.bin"

            create_file(path, size)

            total_files += 1
            total_bytes += size

    print()
    print(f"Files: {total_files}")
    print(f"Bytes: {total_bytes}")
    print(f"MiB: {total_bytes / (1024 * 1024):.2f}")

if __name__ == "__main__":
    main()
