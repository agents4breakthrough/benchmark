#!/usr/bin/env python3
"""Hidden-test generator for general-purpose-memory-allocator: a malloc/free
workload ops file ('a <size>' / 'f <id>'), small and seeded. Called by
verifier.py inside the sandbox with the per-submission seed (env A4B_SEED)."""

import random
from pathlib import Path

N = 30000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    a_count = 0
    with p.open("w") as f:
        for _ in range(N):
            if rng.random() < 0.6 or a_count == 0:
                f.write("a %d\n" % rng.randint(1, 4096))
                a_count += 1
            else:
                f.write("f %d\n" % rng.randint(0, a_count - 1))
    return {"input": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
