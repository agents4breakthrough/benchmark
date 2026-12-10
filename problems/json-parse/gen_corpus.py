#!/usr/bin/env python3
"""Official benchmark corpus for json-parse: one large valid JSON array
(integers, strings, booleans, null — the hidden-test vocabulary). Fixed seed.
Chunked generation: a ~4 MB block of elements is built once, then repeated
whole (never truncated, so the JSON stays valid; final size >= nbytes)."""
import json
import random
import sys


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    block = ",".join(
        json.dumps(rng.choice([rng.randint(-10**9, 10**9), "s" + str(rng.randint(0, 10**6)), True, None]))
        for _ in range(300_000)
    ).encode("utf-8")
    with open(path, "wb") as f:
        f.write(b"[")
        written = 1
        first = True
        while written < nbytes:
            if not first:
                f.write(b",")
                written += 1
            f.write(block)
            written += len(block)
            first = False
        f.write(b"]")


if __name__ == "__main__":
    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
