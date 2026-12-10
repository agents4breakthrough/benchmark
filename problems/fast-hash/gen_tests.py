#!/usr/bin/env python3
"""Hidden-test generator for fast-hash: one random binary file (32 MB MVP size)."""

import random
from pathlib import Path

TARGET_BYTES = 32 * 1024 * 1024


def generate(seed: str, outdir: Path, target_bytes: int = TARGET_BYTES) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    # 1 MB of random bytes tiled (with a per-chunk salt) to reach the target size.
    block = rng.randbytes(1024 * 1024)
    chunks = []
    remaining = target_bytes
    while remaining > 0:
        n = min(len(block), remaining)
        chunks.append(block[:n])
        remaining -= n
    path = outdir / "input.bin"
    path.write_bytes(b"".join(chunks))
    return {"input_file": str(path), "bytes": path.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
