#!/usr/bin/env python3
import random
from pathlib import Path

N = 128


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        f.write("%d\n" % N)
        for _ in range(2 * N):
            f.write(" ".join(str(rng.randint(-128, 127)) for _ in range(N)) + "\n")
    return {"input": str(p), "bytes": p.stat().st_size}
