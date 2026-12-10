#!/usr/bin/env python3
import random
from pathlib import Path

N = 96
D = 24


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        f.write("%d %d\n" % (N, D))
        for _ in range(3 * N):
            f.write(" ".join("%.6f" % rng.uniform(-1, 1) for _ in range(D)) + "\n")
    return {"input": str(p), "bytes": p.stat().st_size}
