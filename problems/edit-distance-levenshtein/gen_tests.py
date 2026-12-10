#!/usr/bin/env python3
"""Hidden-test generator for edit-distance-levenshtein.

A small corpus of 64 records (128 KiB) with the same fixed 2048-byte layout as
the official corpus, from the per-submission seed (env A4B_SEED, never exposed).
"""

from pathlib import Path

import gen_corpus

RECORDS = 64


def generate(seed: str, outdir: Path) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / "input.bin"
    gen_corpus.write_records(str(p), RECORDS, seed + ":edit-distance")
    return {"input": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
