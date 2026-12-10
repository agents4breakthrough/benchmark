#!/usr/bin/env python3
"""Reference (recordman) oracle for large-matrix-transpose: numpy.T on the
apt python3-numpy of Debian 13 - the best known world code for transposing a
large matrix.

Run as: python3 ref_transpose.py <file>

Input contract: raw binary file of n*n float64 values (little-endian,
row-major n x n matrix, n = sqrt(size/8)). The oracle materializes the
transpose (ascontiguousarray of .T - a real data-moving transpose, not a
view) and prints the lowercase md5 hex digest of the transposed matrix's raw
bytes (row-major), one line. Hashing is bit-exact: a transpose never changes
values, so any correct transpose yields the identical digest. The digest is
computed in row blocks so peak RAM stays ~2x the matrix size.
"""

import hashlib
import sys

import numpy as np


def main() -> None:
    path = sys.argv[1]
    a = np.fromfile(path, dtype="<f8")
    n = int(round(a.size ** 0.5))
    if n * n != a.size:
        print("input is not a square matrix of doubles", file=sys.stderr)
        sys.exit(2)
    m = a.reshape(n, n)
    t = np.ascontiguousarray(m.T)  # the actual transpose (data movement)
    h = hashlib.md5()
    step = max(1, min(n, (8 * 1024 * 1024) // (8 * n) or 1))  # ~8 MiB blocks
    for i in range(0, n, step):
        h.update(t[i:i + step].tobytes())
    print(h.hexdigest())


if __name__ == "__main__":
    main()
