#!/usr/bin/env python3
import random
from pathlib import Path

M = 8
N = 400


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        f.write("%d %d\n" % (M, N))
        for _ in range(N):
            f.write("%d\n" % rng.randint(1, 1000))
    return {"input": str(p), "bytes": p.stat().st_size}
