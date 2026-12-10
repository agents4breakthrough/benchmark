#!/usr/bin/env python3
"""Hidden-test generator for fast-fourier-transform-fft-of-2-k-points.

One small raw binary file of n = 4096 interleaved (re, im) float64 pairs
(64 KiB), values uniform in [-1, 1). Called by verifier.py inside the sandbox
with the per-submission seed (env A4B_SEED, never exposed).
"""

import random
import struct
from pathlib import Path

N = 4096  # complex points -> 2*N doubles -> 16*N bytes


def generate(seed: str, outdir: Path) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.bin"
    with p.open("wb") as f:
        for _ in range(N):
            f.write(struct.pack("<dd", rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0)))
    return {"input_file": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
