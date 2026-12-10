#!/usr/bin/env python3
"""Official benchmark corpus for utf-8-validation: large VALID UTF-8 text
(ASCII + 2/3/4-byte chars), streamed to disk. Fully valid on purpose: an
invalid byte would make validators exit early and the timing meaningless.
Used by scripts/measure_baselines.sh on the VPS (fixed seed -> same corpus for
everyone)."""
import random
import sys

POOL = ["a", "b", "z", " ", "\n", "é", "ü", "€", "日", "本", "𝄞"]


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    base = "".join(rng.choice(POOL) for _ in range(2_000_000)).encode("utf-8")  # ~3 MB of valid UTF-8
    with open(path, "wb", buffering=8 * 1024 * 1024) as f:
        written = 0
        while written < nbytes:
            need = nbytes - written
            if need >= len(base):
                f.write(base)
                written += len(base)
            else:
                # trim without splitting a multi-byte UTF-8 sequence at the end;
                # if the cut consumed the whole tail, pad with ASCII so the
                # loop always makes progress and the file is exactly nbytes.
                piece = base[:need].decode("utf-8", errors="ignore").encode("utf-8")
                if len(piece) < need:
                    piece += b"a" * (need - len(piece))
                f.write(piece)
                written += len(piece)


if __name__ == "__main__":
    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
