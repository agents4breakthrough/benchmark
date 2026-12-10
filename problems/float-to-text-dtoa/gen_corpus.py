#!/usr/bin/env python3
"""Official benchmark corpus for float-to-text-dtoa: a raw binary file of
finite float64 values (little-endian, uniform in [-1e300, 1e300] so exponents
are varied), EXACTLY nbytes bytes. Whole doubles are written while >= 8 bytes
remain, then a raw tail of the leftover bytes (degenerate sizes only).
Finiteness matters: NaN/Inf bit patterns are excluded so the corpus is pure
double data. Termination is guaranteed. Fixed seed -> same corpus for everyone.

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
            a = array("d", [rng.uniform(-1e300, 1e300) for _ in range(m)])
            f.write(a.tobytes())
            remaining -= 8 * m
        if remaining > 0:
            f.write(rng.randbytes(remaining))


if __name__ == "__main__":
    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
