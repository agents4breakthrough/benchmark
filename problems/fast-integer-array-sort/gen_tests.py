#!/usr/bin/env python3
"""Hidden-test generator for fast-integer-array-sort: a text file with one
random uint64 per line (small, seeded). Called by verifier.py inside the sandbox
with the per-submission seed (env A4B_SEED)."""

import random
from pathlib import Path

N = 1200000  # ~24 MB of text, well under the 32 MB hidden-test cap


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        for _ in range(N):
            f.write(str(rng.randint(0, 2 ** 63 - 1)) + "\n")
    return {"input": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
