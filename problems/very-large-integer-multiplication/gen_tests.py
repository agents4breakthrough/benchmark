#!/usr/bin/env python3
"""Hidden-test generator for very-large-integer-multiplication: a text file
with two huge hexadecimal integers, one per line (small, seeded). Called by
verifier.py inside the sandbox with the per-submission seed (env A4B_SEED)."""

import random
from pathlib import Path

HEX_DIGITS = 5000  # per operand -> product of ~10k hex chars, tiny and fast


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"

    def big():
        return rng.choice("123456789abcdef") + "".join(
            rng.choice("0123456789abcdef") for _ in range(HEX_DIGITS - 1)
        )

    with p.open("w") as f:
        f.write(big() + "\n")
        f.write(big() + "\n")
    return {"input": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
