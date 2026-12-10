#!/usr/bin/env python3
import random
from pathlib import Path

U = 50000
N = 400000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        for _ in range(N):
            if rng.random() < 0.5:
                f.write("u %d %d\n" % (rng.randrange(U), rng.randrange(U)))
            else:
                f.write("f %d\n" % rng.randrange(U))
    return {"input": str(p), "bytes": p.stat().st_size}
