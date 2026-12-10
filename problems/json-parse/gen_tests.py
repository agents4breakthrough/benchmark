#!/usr/bin/env python3
"""Hidden-test generator for json-parse: one random JSON file (~24 MB MVP size)."""

import json
import random
import string
from pathlib import Path

TARGET_BYTES = 24 * 1024 * 1024


def _rand_value(rng: random.Random, depth: int):
    if depth <= 0:
        return rng.randint(0, 10**9)
    kind = rng.randrange(6)
    if kind == 0:
        return rng.randint(0, 10**9)
    if kind == 1:
        return "".join(rng.choices(string.ascii_letters + string.digits, k=rng.randint(1, 24)))
    if kind == 2:
        return rng.choice([True, False, None])
    if kind == 3:
        return [_rand_value(rng, depth - 1) for _ in range(rng.randint(0, 6))]
    return {f"key{rng.randint(0, 999)}": _rand_value(rng, depth - 1) for _ in range(rng.randint(0, 6))}


def generate(seed: str, outdir: Path, target_bytes: int = TARGET_BYTES) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    doc = []
    size = 0
    while size < target_bytes:
        item = _rand_value(rng, depth=5)
        doc.append(item)
        size += len(json.dumps(item))
    path = outdir / "data.json"
    with path.open("w", encoding="utf-8") as f:
        json.dump(doc, f, separators=(",", ":"))
    return {"json_file": str(path), "bytes": path.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
