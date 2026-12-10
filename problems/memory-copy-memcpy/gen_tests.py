#!/usr/bin/env python3
import random
from pathlib import Path

TARGET = 16 * 1024 * 1024


def generate(seed, outdir):
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    data = rng.randbytes(TARGET)
    p = outdir / "input.bin"
    p.write_bytes(data)
    return {"input": str(p), "bytes": len(data)}
