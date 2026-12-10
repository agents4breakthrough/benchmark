#!/usr/bin/env python3
"""Hidden-test generator for utf-8-validation.

Generates ~16 MB of valid UTF-8 text (ASCII + 2/3/4-byte chars), then with 50%
probability injects one invalid byte sequence at a random position. Called by
verifier.py inside the sandbox with the per-submission seed (env A4B_SEED).
"""

import random
from pathlib import Path

TARGET_BYTES = 16 * 1024 * 1024

_POOL = ["a", "b", "z", " ", "\n", "é", "ü", "€", "日", "本", "𝄞"]
_BAD = [b"\xff", b"\xc3\x28", b"\xe2\x82", b"\xf0\x9f\x92", b"\xc0\xaf"]


def generate(seed: str, outdir: Path, target_bytes: int = TARGET_BYTES) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    chunks = []
    size = 0
    while size < target_bytes:
        w = rng.choice(_POOL)
        chunks.append(w)
        size += len(w.encode("utf-8"))
    data = "".join(chunks).encode("utf-8")
    if rng.random() < 0.5:
        pos = rng.randrange(0, len(data))
        data = data[:pos] + rng.choice(_BAD) + data[pos:]
    path = outdir / "input.bin"
    path.write_bytes(data)
    return {"input_file": str(path), "bytes": len(data)}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
