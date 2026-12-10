#!/usr/bin/env python3
"""Hidden-test generator for x86-64-code-generation: a small container file
holding a handful of deterministic C sources. Called by verifier.py inside the
sandbox with the per-submission seed (env A4B_SEED).

Container format (little-endian), repeated until EOF:
    u32 name_len | name bytes | u64 src_len | src bytes
"""

import random
import struct
from pathlib import Path

NFILES = 6
FILE_BYTES = 4096


def _source(rng, idx):
    parts = []
    size = 0
    n = 0
    while size < FILE_BYTES:
        a = rng.randint(1, 1000)
        b = rng.randint(0, 1000)
        s = rng.randint(1, 30)
        c = rng.randint(1, 100)
        line = "long f%d_%d(long x){return ((x*%d+%d)^(x>>%d))-x*%d;}\n" % (idx, n, a, b, s, c)
        parts.append(line)
        size += len(line)
        n += 1
    return "".join(parts).encode("ascii")


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.bin"
    with p.open("wb") as f:
        for i in range(NFILES):
            name = ("f%06d.c" % i).encode("ascii")
            src = _source(rng, i)
            f.write(struct.pack("<I", len(name)) + name + struct.pack("<Q", len(src)) + src)
    return {"input": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
