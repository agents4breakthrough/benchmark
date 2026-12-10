#!/usr/bin/env python3
"""Official benchmark corpus for fast-fourier-transform-fft-of-2-k-points:
a raw binary file of interleaved (re, im) float64 pairs (little-endian),
values uniform in [-1, 1), EXACTLY nbytes bytes. For the official
benchmark_bytes (256 MiB) this is n = nbytes/16 = 2^24 complex points.
Termination is guaranteed: whole doubles are written while >= 8 bytes remain,
then a raw tail of the leftover bytes. Fixed seed -> same corpus for everyone.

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
            a = array("d", [rng.uniform(-1.0, 1.0) for _ in range(m)])
            f.write(a.tobytes())
            remaining -= 8 * m
        if remaining > 0:
            f.write(rng.randbytes(remaining))


if __name__ == "__main__":
    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
