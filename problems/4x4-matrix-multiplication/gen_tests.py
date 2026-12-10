#!/usr/bin/env python3
import random
from pathlib import Path

N = 20000
M = 4


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        for _ in range(N):
            f.write(" ".join("%.6f" % rng.uniform(-1, 1) for _ in range(2 * M * M)) + "\n")
    return {"input": str(p), "bytes": p.stat().st_size}
