#!/usr/bin/env python3
"""Official benchmark corpus for fast-integer-array-sort: a text file of
random uint64, one per line, EXACTLY nbytes bytes. Used by
scripts/measure_baselines.sh on the VPS (fixed seed -> same corpus for
everyone). The generator always terminates and writes exactly nbytes: the tail
is trimmed at the last newline and the remaining bytes are emitted as one
final (leading-zeros padded) number, so the loop can never stall.
"""

import random


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    # base block of random integer lines (~1 MiB)
    lines = []
    size = 0
    while size < (1 << 20):
        s = str(rng.randint(0, 2 ** 64 - 1)) + "\n"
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
                if rem > 0:
                    # one final number of exactly rem bytes (leading zeros are
                    # valid for the parser; no newline needed at EOF)
                    piece += b"0" * (rem - 1) + b"9"
                f.write(piece)
                written += len(piece)


if __name__ == "__main__":
    import sys

    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
