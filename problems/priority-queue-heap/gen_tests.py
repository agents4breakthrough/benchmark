#!/usr/bin/env python3
"""Hidden-test generator for priority-queue-heap: an ops file of 'p <int>'
pushes and 'o' pops (small, seeded). Called by verifier.py inside the sandbox
with the per-submission seed (env A4B_SEED)."""

import random
from pathlib import Path

N = 800000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    size = 0
    with p.open("w") as f:
        for _ in range(N):
            if size == 0 or rng.random() < 0.55:
                f.write("p %d\n" % rng.randint(0, 10 ** 9))
                size += 1
            else:
                f.write("o\n")
                size -= 1
    return {"input": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
