#!/usr/bin/env python3
import random
from pathlib import Path

N = 100000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        for _ in range(N):
            f.write("%.6f %.6f\n" % (rng.uniform(-1000, 1000), rng.uniform(-1000, 1000)))
    return {"input": str(p), "bytes": p.stat().st_size}
