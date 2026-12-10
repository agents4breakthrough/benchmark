#!/usr/bin/env python3
"""Hidden-test generator for hash-table-dictionary: an ops file of
'i <key> <value>' inserts and 'g <key>' lookups (small, seeded). Called by
verifier.py inside the sandbox with the per-submission seed (env A4B_SEED)."""

import random
import string
from pathlib import Path

N = 400000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        for _ in range(N):
            k = "".join(rng.choice(string.ascii_lowercase) for _ in range(12))
            if rng.random() < 0.7:
                f.write("i %s %d\n" % (k, rng.randint(0, 10 ** 9)))
            else:
                f.write("g %s\n" % k)
    return {"input": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
