#!/usr/bin/env python3
import random
from pathlib import Path

K = 50
CORPUS = 2000000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    pats = []
    with p.open("w") as f:
        f.write("%d\n" % K)
        for _ in range(K):
            pat = "".join(rng.choice("abcdefghij") for _ in range(rng.randint(3, 8)))
            pats.append(pat)
            f.write(pat + "\n")
        f.write("".join(rng.choice("abcdefghij") for _ in range(CORPUS)) + "\n")
    return {"input": str(p), "bytes": p.stat().st_size}
