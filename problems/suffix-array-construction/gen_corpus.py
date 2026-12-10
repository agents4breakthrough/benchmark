#!/usr/bin/env python3
"""Official benchmark corpus for suffix-array-construction.

A DNA text (alphabet A/C/G/T) of EXACTLY nbytes bytes, generated from the
protocol seed: same seed and size -> same corpus everywhere (the baseline's
SHA-256 is stored with it). 64 MiB is the official size: divsufsort builds it in
a few seconds on one pinned core, so five runs fit the submission cap with a
wide margin.
"""

import random

# byte value k -> "ACGT"[k % 4]
_DNA = bytes.maketrans(bytes(range(256)), (b"ACGT" * 64))


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    with open(path, "wb", buffering=8 << 20) as f:
        left = int(nbytes)
        while left > 0:
            n = min(8 << 20, left)
            f.write(rng.randbytes(n).translate(_DNA))
            left -= n


if __name__ == "__main__":
    import sys

    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
