#!/usr/bin/env python3
import random
from pathlib import Path

NV = 1500
M = 6000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        f.write("%d %d\n" % (NV, M))
        for _ in range(M):
            f.write("%d %d %.6f\n" % (rng.randrange(NV), rng.randrange(NV), rng.uniform(0.1, 100)))
        f.write("0\n")
    return {"input": str(p), "bytes": p.stat().st_size}
