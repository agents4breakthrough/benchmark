#!/usr/bin/env python3
"""Official benchmark corpus for edit-distance-levenshtein.

Fixed 2048-byte records, exactly RECORD bytes each:

    uint32 little-endian lenA
    uint32 little-endian lenB
    lenA bytes of A
    lenB bytes of B
    zero padding up to 2048 bytes

Official records use lenA = lenB = 1020 and B is A with ~4 % substitutions (a
realistic diff workload, not two unrelated random strings). A trailing remainder
shorter than one record is zero padding and is ignored by the oracle, so the
file is EXACTLY nbytes bytes for any nbytes.
"""

import random

RECORD = 2048
LEN = 1020
# byte value k -> "ACGT"[k % 4]
_DNA = bytes.maketrans(bytes(range(256)), (b"ACGT" * 64))
_COMPLEMENT = {ord("A"): ord("C"), ord("C"): ord("G"), ord("G"): ord("T"), ord("T"): ord("A")}


def _record(rng) -> bytes:
    a = rng.randbytes(LEN).translate(_DNA)
    b = bytearray(a)
    for i in rng.sample(range(LEN), LEN // 25):  # ~4 % substitutions
        b[i] = _COMPLEMENT[b[i]]
    head = LEN.to_bytes(4, "little") * 2
    body = a + bytes(b)
    return head + body + b"\x00" * (RECORD - len(head) - len(body))


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    nbytes = int(nbytes)
    full, rest = divmod(nbytes, RECORD)
    with open(path, "wb", buffering=8 << 20) as f:
        for _ in range(full):
            f.write(_record(rng))
        if rest:
            f.write(b"\x00" * rest)


def write_records(path, count, seed):
    """Small corpus (hidden tests) with the same record layout."""
    rng = random.Random(seed)
    with open(path, "wb", buffering=1 << 20) as f:
        for _ in range(count):
            f.write(_record(rng))


if __name__ == "__main__":
    import sys

    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
