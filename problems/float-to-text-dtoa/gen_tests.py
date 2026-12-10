#!/usr/bin/env python3
"""Hidden-test generator for float-to-text-dtoa.

One small raw binary file of 200,000 little-endian float64 values (~1.6 MiB),
finite, uniform in [-1e6, 1e6]. Called by verifier.py inside the sandbox with
the per-submission seed (env A4B_SEED, never exposed).
"""

import random
from array import array
from pathlib import Path

N = 200_000


def generate(seed: str, outdir: Path) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.bin"
    a = array("d", [rng.uniform(-1e6, 1e6) for _ in range(N)])
    p.write_bytes(a.tobytes())
    return {"input_file": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
