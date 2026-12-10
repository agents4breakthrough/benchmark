#!/usr/bin/env python3
import json
import sys

import numpy as np

n = int(open(sys.argv[1]).read().strip())
lines = open(sys.argv[2]).read().split()
r = int(lines[0])
n2 = n * n
vals = [float(x) for x in lines[1:1 + 3 * r * n2]]
T = np.zeros((n2, n2, n2))
for p in range(n):
    for j in range(n):
        for q in range(n):
            T[p * n + j, j * n + q, p * n + q] = 1.0
R = np.zeros((n2, n2, n2))
for t in range(r):
    a = np.array(vals[3 * t * n2:3 * t * n2 + n2])
    b = np.array(vals[3 * t * n2 + n2:3 * t * n2 + 2 * n2])
    c = np.array(vals[3 * t * n2 + 2 * n2:3 * t * n2 + 3 * n2])
    R += np.einsum("i,j,k->ijk", a, b, c)
valid = bool(np.allclose(T, R, atol=1e-6))
print(json.dumps({"valid": valid, "score": r if valid else None}))
