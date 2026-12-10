#!/usr/bin/env python3
"""Official benchmark corpus for hash-table-dictionary: an ops file of
'i <key> <value>' / 'g <key>' lines, EXACTLY nbytes bytes. Used by
scripts/measure_baselines.sh on the VPS (fixed seed -> same corpus for
everyone). Always terminates and writes exactly nbytes: the tail is trimmed at
the last newline; a remaining tail of >= 4 bytes becomes one exact-length
'g <aaa...>\\n' line, a smaller remainder is padded with blank lines (the
oracle skips empty lines).
"""

import random
import string


def _line(rng):
    k = "".join(rng.choice(string.ascii_lowercase) for _ in range(12))
    if rng.random() < 0.7:
        return "i %s %d\n" % (k, rng.randint(0, 10 ** 9))
    return "g %s\n" % k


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
