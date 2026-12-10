#!/usr/bin/env python3
"""Official benchmark corpus for regular-expression-search: pure ASCII text
(the problem contract says the corpus is pure ASCII). Fixed seed -> same corpus
for everyone."""
import random
import sys

TABLE = bytes((i % 95) + 32 for i in range(256))  # map any byte into printable ASCII


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    with open(path, "wb") as f:
        remaining = nbytes
        while remaining > 0:
            chunk = rng.randbytes(min(8 << 20, remaining)).translate(TABLE)
            f.write(chunk)
            remaining -= len(chunk)


if __name__ == "__main__":
    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
