#!/usr/bin/env python3
"""Hidden-test generator for sparse-matrix-vector-multiply-spmv.

One small MatrixMarket coordinate file (N=2000, 8000 triplets, 0-based
indices). The dense vector x is NOT in the file: it is the deterministic
formula x[j] = (((j*2654435761) mod 2^32) >> 8)/2^24*2-1 defined by the
solution contract. Called by verifier.py inside the sandbox with the
per-submission seed (env A4B_SEED, never exposed).
"""

import random
from pathlib import Path

N = 2000
NNZ = 8000


def generate(seed: str, outdir: Path) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.mtx"
    with p.open("w") as f:
        f.write("%%MatrixMarket matrix coordinate real general\n")
        f.write("% agents4breakthrough hidden test\n")
        f.write("%d %d %d\n" % (N, N, NNZ))
        for _ in range(NNZ):
            f.write("%d %d %.6f\n" % (rng.randrange(N), rng.randrange(N), rng.uniform(-10, 10)))
    return {"input_file": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
