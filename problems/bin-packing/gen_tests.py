#!/usr/bin/env python3
import random
from pathlib import Path

C = 1000
N = 300


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        f.write("%d %d\n" % (C, N))
        for _ in range(N):
            f.write("%d\n" % rng.randint(1, 500))
    return {"input": str(p), "bytes": p.stat().st_size}
