#!/usr/bin/env python3
"""Official benchmark corpus for x86-64-code-generation: a container file of
deterministic C sources, EXACTLY nbytes bytes. Used by
scripts/measure_baselines.sh on the VPS (fixed seed -> same corpus for
everyone). Throughput = corpus bytes compiled per second by `clang -O2 -c`.

Container format (little-endian), repeated until EOF:
    u32 name_len | name bytes | u64 src_len | src bytes

Always terminates and writes exactly nbytes: sources are ~64 KiB each, the
final record is padded with newlines (valid C) to hit the exact size; sizes too
small for one record degenerate to zero padding.
"""

import random
import struct

RECORD_TARGET = 65536  # bytes of C per record


def _source_exact(rng, idx, take):
    """Exactly `take` bytes of valid C (whole functions, then newline padding)."""
    parts = []
    size = 0
    n = 0
    while True:
        line = "long f%d_%d(long x){return ((x*%d+%d)^(x>>%d))-x*%d;}\n" % (
            idx, n, rng.randint(1, 1000), rng.randint(0, 1000),
            rng.randint(1, 30), rng.randint(1, 100))
        if size + len(line) > take:
            break
        parts.append(line)
        size += len(line)
        n += 1
    src = "".join(parts).encode("ascii")
    if len(src) < take:
        src += b"\n" * (take - len(src))
    return src


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    out = bytearray()
    i = 0
    while True:
        name = ("f%06d.c" % i).encode("ascii")
        overhead = 4 + len(name) + 8
        rem = nbytes - len(out)
        if rem <= overhead + 1:
            break
        take = min(RECORD_TARGET, rem - overhead)
        src = _source_exact(rng, i, take)
        assert len(src) == take
        out += struct.pack("<I", len(name)) + name + struct.pack("<Q", len(src)) + src
        i += 1
    rem = nbytes - len(out)
    if rem > 0:
        if rem >= 4 + len(b"last.c") + 8 + 1:
            name = b"last.c"
            overhead = 4 + len(name) + 8
            src = b"\n" * (rem - overhead)
            out += struct.pack("<I", len(name)) + name + struct.pack("<Q", len(src)) + src
            rem = nbytes - len(out)
        out += b"\0" * rem  # degenerate edge sizes (1,2,3,5): exact length only
    with open(path, "wb", buffering=8 << 20) as f:
        f.write(bytes(out))


if __name__ == "__main__":
    import sys

    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
