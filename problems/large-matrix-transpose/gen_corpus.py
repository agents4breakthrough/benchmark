#!/usr/bin/env python3
"""Official benchmark corpus for large-matrix-transpose: a raw binary file of
float64 values (little-endian, row-major n x n matrix), EXACTLY nbytes bytes.
For the official benchmark_bytes (512 MiB = 536870912) this is exactly
n = sqrt(nbytes/8) = 8192 -> an 8192 x 8192 matrix. Whole doubles are written
while >= 8 bytes remain, then a raw tail of the leftover bytes (only for
degenerate non-multiple-of-8 sizes). Termination is guaranteed.
Fixed seed -> same corpus for everyone.

Used by scripts/measure_baselines.sh on the VPS via speedlib.py gen-corpus."""

import random
import sys
from array import array

CHUNK = 1_000_000  # doubles per write batch


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    with open(path, "wb", buffering=8 * 1024 * 1024) as f:
        remaining = nbytes
        while remaining >= 8:
            m = min(CHUNK, remaining // 8)
            a = array("d", [rng.uniform(-1000.0, 1000.0) for _ in range(m)])
            f.write(a.tobytes())
            remaining -= 8 * m
        if remaining > 0:
            f.write(rng.randbytes(remaining))


if __name__ == "__main__":
    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
