#!/usr/bin/env python3
"""Official benchmark corpus for sparse-matrix-vector-multiply-spmv: ONE
MatrixMarket coordinate file of EXACTLY nbytes bytes (N x N, 0-based triplets).

The size line uses a fixed-width zero-padded NNZ field which is patched in
place (same width) once the triplet count is known, so the file is always
exactly nbytes bytes and stays a valid MatrixMarket file (leading zeros are
valid integers for %d readers). The final triplet line is padded with extra
decimal digits of its value so the last write lands exactly on nbytes; for
degenerate remainders of 1..7 bytes a raw tail is written (never read by the
oracle, which consumes exactly NNZ triplets). Termination is guaranteed.
Fixed seed -> same corpus for everyone.

Used by scripts/measure_baselines.sh on the VPS via speedlib.py gen-corpus."""

import random
import sys

N = 1048576        # matrix is N x N
NNZ_FIELD = 18     # width of the zero-padded NNZ header field
TAIL_MIN = 64      # below this many remaining bytes, emit the padded final line

BANNER = b"%%MatrixMarket matrix coordinate real general\n"
COMMENT = b"% agents4breakthrough official spmv corpus\n"


def _size_line(nnz):
    return ("%d %d %0*d\n" % (N, N, NNZ_FIELD, nnz)).encode("ascii")


def generate(path, nbytes, seed):
    rng = random.Random(seed)
    header = BANNER + COMMENT + _size_line(0)
    if nbytes < len(header) + 8:
        # degenerate tiny size (local tests): exact-size random bytes
        with open(path, "wb") as f:
            f.write(rng.randbytes(nbytes))
        return
    with open(path, "wb", buffering=8 * 1024 * 1024) as f:
        f.write(header)
        written = len(header)
        nnz = 0
        while nbytes - written > TAIL_MIN:
            r = rng.randrange(N)
            c = rng.randrange(N)
            v = rng.uniform(-10, 10)
            line = b"%d %d %.6f\n" % (r, c, v)
            f.write(line)
            written += len(line)
            nnz += 1
        rem = nbytes - written
        if rem > 0:
            if rem >= 8:
                # padded final triplet: "1 1 0.<digits>\n" of exactly rem bytes
                digits = rem - len(b"1 1 0.\n")
                f.write(b"1 1 0." + b"3" * digits + b"\n")
                nnz += 1
            else:
                # 1..7 leftover bytes: raw tail (never parsed: exactly NNZ triplets)
                f.write(rng.randbytes(rem))
            written += rem
        assert written == nbytes
        # patch the NNZ field in place (fixed width -> same header length)
        f.seek(len(BANNER) + len(COMMENT))
        f.write(_size_line(nnz))


if __name__ == "__main__":
    generate(sys.argv[1], int(sys.argv[2]), sys.argv[3])
