#!/usr/bin/env python3
import random
from pathlib import Path

N = 1500


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        for _ in range(N):
            f.write("%.6f %.6f\n" % (rng.uniform(-10000, 10000), rng.uniform(-10000, 10000)))
    return {"input": str(p), "bytes": p.stat().st_size}
