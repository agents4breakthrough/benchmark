#!/usr/bin/env python3
import random
from pathlib import Path

PAIRS = 50
LEN = 280


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    with p.open("w") as f:
        for _ in range(PAIRS):
            a = "".join(rng.choice("abcd") for _ in range(LEN))
            b = "".join(rng.choice("abcd") for _ in range(LEN))
            f.write(a + " " + b + "\n")
    return {"input": str(p), "bytes": p.stat().st_size}
