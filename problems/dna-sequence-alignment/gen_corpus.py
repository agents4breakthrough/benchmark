#!/usr/bin/env python3
"""Official benchmark corpus for dna-sequence-alignment: ONE FASTQ file of
exactly nbytes bytes. Record 0 = reference genome (1 Mbp, single record);
all other records = 150 bp reads sampled from the reference with 0..5 point
mutations so that alignments exist. The last record is padded (sequence and
quality lines grown with 'A'/'I') so the file is always EXACTLY nbytes and
generation always terminates. Fixed seed -> same corpus for everyone.

Used by scripts/measure_baselines.sh on the VPS via speedlib.py gen-corpus."""

import random
import sys

REF_LEN = 1_000_000
READ_LEN = 150
FULL_REC = 11 + (READ_LEN + 1) + 2 + (READ_LEN + 1)  # "@r%08d\n" + seq + "+\n" + qual


def _record(name: str, seq: str) -> bytes:
    return ("@%s\n%s\n+\n%s\n" % (name, seq, "I" * len(seq))).encode("ascii")


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    ref = "".join(rng.choice("ACGT") for _ in range(REF_LEN))
    ref_rec = _record("ref", ref)
    if nbytes <= len(ref_rec):
        with open(path, "wb") as f:
            f.write(ref_rec[:nbytes])
        return
    with open(path, "wb", buffering=8 * 1024 * 1024) as f:
        f.write(ref_rec)
        written = len(ref_rec)
        i = 0
        while True:
            rem = nbytes - written
            if rem == 0:
                break
            if rem >= FULL_REC:
                start = rng.randrange(0, REF_LEN - READ_LEN)
                seq = ref[start:start + READ_LEN]
                for _ in range(rng.randrange(0, 6)):
                    pos = rng.randrange(READ_LEN)
                    b = rng.choice("ACGT")
                    if b != seq[pos]:
                        seq = seq[:pos] + b + seq[pos + 1:]
                rec = _record("r%08d" % i, seq)
                assert len(rec) == FULL_REC
                f.write(rec)
                written += len(rec)
                i += 1
                continue
            # Final record padded to exactly rem bytes:
            # len("@"+name+"\n"+seq+"\n+\n"+qual+"\n") = L + 2s + 6 with L=len(name).
            L = None
            for cand in (1, 2, 3):
                if rem - cand - 6 >= 2 and (rem - cand - 6) % 2 == 0:
                    L = cand
                    break
            if L is None:
                # degenerate tiny remainder (< 9 bytes): raw tail, still exact size
                f.write(rng.randbytes(rem))
                written += rem
                break
            s = (rem - L - 6) // 2
            rec = _record("x" * L, "A" * s)
            assert len(rec) == rem
            f.write(rec)
            written += rem


if __name__ == "__main__":
    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
