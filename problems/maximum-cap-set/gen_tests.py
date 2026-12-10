#!/usr/bin/env python3
from pathlib import Path


def generate(seed, outdir):
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.txt"
    p.write_text("6\n")
    return {"input": str(p), "bytes": 2}
