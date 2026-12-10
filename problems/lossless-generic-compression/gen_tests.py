#!/usr/bin/env python3
import random
from pathlib import Path

N = 1100000
WORDS = [b"alpha", b"beta", b"gamma", b"delta", b"epsilon", b"zeta", b"eta", b"theta"]


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.bin"
    with p.open("wb") as f:
        for _ in range(N):
            f.write(rng.choice(WORDS) + b" ")
    return {"input": str(p), "bytes": p.stat().st_size}
