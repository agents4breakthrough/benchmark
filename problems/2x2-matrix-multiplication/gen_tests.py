#!/usr/bin/env python3
import random
from pathlib import Path

N = 100_000


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / 'input.txt'
    with p.open('w') as f:
        for _ in range(N):
            f.write(' '.join(f'{rng.uniform(-1, 1):.6f}' for _ in range(8)) + chr(10))
    return {'input': str(p), 'bytes': p.stat().st_size}
