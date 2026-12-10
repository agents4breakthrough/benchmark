#!/usr/bin/env python3
import random
from pathlib import Path


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    p.write_text(str(rng.choice([12, 13, 14, 15, 16])) + "\n")
    return {"input": str(p), "bytes": 3}
