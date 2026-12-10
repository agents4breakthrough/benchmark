#!/usr/bin/env python3
"""Hidden-test generator for large-matrix-transpose.

One small raw binary file of n*n = 256*256 float64 values (512 KiB,
row-major). Called by verifier.py inside the sandbox with the per-submission
seed (env A4B_SEED, never exposed).
"""

import random
from array import array
from pathlib import Path

N = 256


def generate(seed: str, outdir: Path) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.bin"
    a = array("d", [rng.uniform(-1000.0, 1000.0) for _ in range(N * N)])
    p.write_bytes(a.tobytes())
    return {"input_file": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
