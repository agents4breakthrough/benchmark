#!/usr/bin/env python3
"""Hidden-test generator for string-search.

Generates a random text corpus and a rare pattern inserted at random
positions. Called by verifier.py inside the sandbox with the per-submission
seed (env A4B_SEED). The seed never leaves the server.
"""

import random
import string
from pathlib import Path

CORPUS_BYTES = 32 * 1024 * 1024  # MVP sandbox size (sheet protocol: 10 GB in production)
PATTERN_LEN = 16
OCCURRENCES = 64


def generate(seed: str, outdir: Path, corpus_bytes: int = CORPUS_BYTES) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    alphabet = string.ascii_lowercase
    words = ["".join(rng.choices(alphabet, k=rng.randint(3, 12))) for _ in range(4000)]

    buf = bytearray()
    while len(buf) < corpus_bytes:
        buf += rng.choice(words).encode("ascii") + b" "

    # A pattern that cannot occur by chance in the random words (uppercase+digits).
    pattern = "".join(rng.choices(string.ascii_uppercase + string.digits, k=PATTERN_LEN))
    for _ in range(OCCURRENCES):
        pos = rng.randrange(0, len(buf))
        buf[pos:pos] = pattern.encode("ascii") + b" "

    corpus = outdir / "corpus.bin"
    corpus.write_bytes(bytes(buf))
    (outdir / "pattern.txt").write_text(pattern, encoding="ascii")
    return {"corpus": str(corpus), "pattern": pattern, "corpus_bytes": len(buf)}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    info = generate(os.environ.get("A4B_SEED", "demo"), out)
    print(info)
