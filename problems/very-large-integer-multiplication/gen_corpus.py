#!/usr/bin/env python3
"""Official benchmark corpus for very-large-integer-multiplication: a text
file with two huge hexadecimal integers (one per line, no trailing newline),
EXACTLY nbytes bytes. Used by scripts/measure_baselines.sh on the VPS (fixed
seed -> same corpus for everyone). Always terminates and writes exactly
nbytes: the two lines split the file size; sizes too small for two lines
degenerate to zero padding.
"""

import random

HEX = "0123456789abcdef"


def _hexline(rng, n):
    if n <= 0:
        return ""
    return rng.choice("123456789abcdef") + "".join(rng.choice(HEX) for _ in range(n - 1))


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    if nbytes >= 2:
        l1 = (nbytes - 1) // 2
        l2 = nbytes - 1 - l1
        data = (_hexline(rng, l1) + "\n" + _hexline(rng, l2)).encode("ascii")
    else:
        data = b"\0" * nbytes  # degenerate edge sizes (1 byte): exact length only
    assert len(data) == nbytes
    with open(path, "wb", buffering=8 << 20) as f:
        f.write(data)


if __name__ == "__main__":
    import sys

    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
