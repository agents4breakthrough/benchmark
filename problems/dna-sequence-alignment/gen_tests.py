#!/usr/bin/env python3
"""Hidden-test generator for dna-sequence-alignment.

One small FASTQ file: the FIRST record is the reference genome (20 kbp),
the following records are 150 bp reads sampled from the reference with a few
point mutations (so alignments exist). Called by verifier.py inside the
sandbox with the per-submission seed (env A4B_SEED, never exposed).
"""

import random
from pathlib import Path

REF_LEN = 20_000
READ_LEN = 150
N_READS = 200


def generate(seed: str, outdir: Path) -> dict:
    rng = random.Random(seed)
    outdir.mkdir(parents=True, exist_ok=True)
    ref = "".join(rng.choice("ACGT") for _ in range(REF_LEN))
    p = outdir / "input.fastq"
    with p.open("w") as f:
        f.write("@ref\n%s\n+\n%s\n" % (ref, "I" * REF_LEN))
        for i in range(N_READS):
            start = rng.randrange(0, REF_LEN - READ_LEN)
            seq = ref[start:start + READ_LEN]
            for _ in range(rng.randrange(0, 6)):
                pos = rng.randrange(READ_LEN)
                b = rng.choice("ACGT")
                if b != seq[pos]:
                    seq = seq[:pos] + b + seq[pos + 1:]
            f.write("@r%08d\n%s\n+\n%s\n" % (i, seq, "I" * READ_LEN))
    return {"input_file": str(p), "bytes": p.stat().st_size}


if __name__ == "__main__":
    import os
    import sys

    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/work/tests")
    print(generate(os.environ.get("A4B_SEED", "demo"), out))
