#!/usr/bin/env python3
"""Hidden-test generator for suffix-array-construction.

One small DNA text (200 KB) per submission, from the per-submission seed
(env A4B_SEED, never exposed). Same shape as the official corpus (see
gen_corpus.py), just small enough to be compared byte for byte.
"""

import random
from pathlib import Path

import gen_corpus

SIZE = 200_000


def generate(seed: str, outdir: Path) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    gen_corpus.generate(str(p), SIZE, seed + ":suffix-array")
    return {"input": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
