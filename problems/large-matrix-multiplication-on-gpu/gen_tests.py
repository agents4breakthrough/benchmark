#!/usr/bin/env python3
import random
from pathlib import Path

T = 6
N = 64


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        f.write("%d %d\n" % (T, N))
        for _ in range(T):
            for _ in range(2 * N):
                f.write(" ".join("%.6f" % rng.uniform(-1, 1) for _ in range(N)) + "\n")
    return {"input": str(p), "bytes": p.stat().st_size}
