#!/usr/bin/env python3
"""Hidden-test generator for integer-to-text-itoa.

One small raw binary file of 100,000 little-endian uint64 values (800 KiB).
Called by verifier.py inside the sandbox with the per-submission seed
(env A4B_SEED, never exposed).
"""

import random
from array import array
from pathlib import Path

N = 100_000


def generate(seed: str, outdir: Path) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.bin"
    a = array("Q", [rng.getrandbits(64) for _ in range(N)])
    p.write_bytes(a.tobytes())
    return {"input_file": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
