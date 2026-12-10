#!/usr/bin/env python3
import random
from pathlib import Path

T = 3
N = 8


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        f.write("%d\n" % T)
        for _ in range(T):
            f.write("%d\n" % N)
            for _ in range(N):
                f.write(" ".join("%.6f" % rng.uniform(1, 100) for _ in range(N)) + "\n")
    return {"input": str(p), "bytes": p.stat().st_size}
