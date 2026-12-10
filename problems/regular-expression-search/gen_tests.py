#!/usr/bin/env python3
"""Hidden-test generator for regular-expression-search.

Generates a pure-ASCII text corpus and picks one regex pattern from a small
set (emails, phone numbers, hex colors), inserting realistic matches at random
positions. Called by verifier.py inside the sandbox with the per-submission
seed (env A4B_SEED).
"""

import random
import string
from pathlib import Path

CORPUS_BYTES = 16 * 1024 * 1024  # MVP sandbox size

PATTERNS = [
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    r"\b\d{3}[-.]\d{3}[-.]\d{4}\b",
    r"#[0-9a-fA-F]{6}\b",
]


def _rand_email(rng):
    return "".join(rng.choices(string.ascii_lowercase, k=rng.randint(5, 12))) + "@" + \
        "".join(rng.choices(string.ascii_lowercase, k=rng.randint(4, 10))) + ".com"


def _rand_phone(rng):
    return f"{rng.randint(100,999)}-{rng.randint(100,999)}-{rng.randint(1000,9999)}"


def _rand_hexcolor(rng):
    return "#" + "".join(rng.choices("0123456789abcdef", k=6))


def generate(seed: str, outdir: Path, corpus_bytes: int = CORPUS_BYTES) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    pattern = rng.choice(PATTERNS)
    maker = {PATTERNS[0]: _rand_email, PATTERNS[1]: _rand_phone, PATTERNS[2]: _rand_hexcolor}[pattern]

    words = ["".join(rng.choices(string.ascii_lowercase, k=rng.randint(3, 12))) for _ in range(4000)]
    buf = bytearray()
    while len(buf) < corpus_bytes:
        buf += rng.choice(words).encode("ascii") + b" "
    for _ in range(200):
        pos = rng.randrange(0, len(buf))
        buf[pos:pos] = maker(rng).encode("ascii") + b" "

    corpus = outdir / "corpus.bin"
    corpus.write_bytes(bytes(buf))
    (outdir / "pattern.txt").write_text(pattern, encoding="ascii")
    return {"corpus": str(corpus), "pattern": pattern, "corpus_bytes": len(buf)}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
