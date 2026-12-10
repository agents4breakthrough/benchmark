#!/usr/bin/env python3
import random
from pathlib import Path

N = 200_000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / 'input.txt'
    with p.open('w') as f:
        for _ in range(N):
            f.write(' '.join(str(rng.randint(0, 10**9)) for _ in range(5)) + chr(10))
    return {'input': str(p), 'bytes': p.stat().st_size}
