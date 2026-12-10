#!/usr/bin/env python3
"""Hidden-test generator for b-tree-database-index: an ordered ops file of
'i <key> <value>' inserts, 'g <key>' lookups, 'r <lo> <hi>' range counts
(small, seeded). Called by verifier.py inside the sandbox with the
per-submission seed (env A4B_SEED)."""

import random
import string
from pathlib import Path

N = 200000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"

    def key():
        return "".join(rng.choice(string.ascii_lowercase) for _ in range(12))

    with p.open("w") as f:
        for _ in range(N):
            r = rng.random()
            if r < 0.6:
                f.write("i %s %d\n" % (key(), rng.randint(0, 10 ** 9)))
            elif r < 0.9:
                f.write("g %s\n" % key())
            else:
                a, b = key(), key()
                if b < a:
                    a, b = b, a
                f.write("r %s %s\n" % (a, b))
    return {"input": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
