#!/usr/bin/env python3
"""Official benchmark corpus for b-tree-database-index: an ops file of
'i <key> <value>' / 'g <key>' / 'r <lo> <hi>' lines, EXACTLY nbytes bytes. Used
by scripts/measure_baselines.sh on the VPS (fixed seed -> same corpus for
everyone). Always terminates and writes exactly nbytes: the tail is trimmed at
the last newline; a remaining tail of >= 4 bytes becomes one exact-length
'g <aaa...>\\n' line, a smaller remainder is padded with blank lines (the
oracle skips empty lines).
"""

import random
import string


def _line(rng):
    r = rng.random()
    k = lambda: "".join(rng.choice(string.ascii_lowercase) for _ in range(8))
    if r < 0.4:
        return "i %s %d\n" % (k(), rng.randint(0, 999999))
    if r < 0.8:
        return "g %s\n" % k()
    # Range counts are BOUNDED (decision 2026-12-10): a range spans at most a
    # few dozen keys inside one 6-character prefix. An unbounded range count
    # walks every entry in [lo, hi], so with ranges drawn over the whole key
    # space the cost of one pass grew with the number of keys in the table —
    # the 64 MiB corpus then took tens of minutes instead of seconds. The ops
    # format and the meaning of 'r <lo> <hi>' are unchanged; only the
    # distribution of the ranges is.
    prefix = "".join(rng.choice(string.ascii_lowercase) for _ in range(6))
    a = rng.randrange(26)
    b = min(25, a + rng.randrange(0, 4))  # span <= 4 * 26 keys
    return "r %s%sa %s%sz\n" % (
        prefix, string.ascii_lowercase[a], prefix, string.ascii_lowercase[b],
    )


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    lines = []
    size = 0
    while size < (1 << 20):
        s = _line(rng)
        lines.append(s)
        size += len(s)
    base = "".join(lines).encode("ascii")
    with open(path, "wb", buffering=8 << 20) as f:
        written = 0
        while written < nbytes:
            need = nbytes - written
            if need >= len(base):
                f.write(base)
                written += len(base)
            else:
                piece = base[:need]
                cut = piece.rfind(b"\n")
                if cut >= 0:
                    piece = piece[: cut + 1]
                rem = need - len(piece)
                if rem >= 4:
                    piece += b"g " + b"a" * (rem - 3) + b"\n"
                else:
                    piece += b"\n" * rem  # blank lines: skipped by the oracle
                f.write(piece)
                written += len(piece)


if __name__ == "__main__":
    import sys

    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
