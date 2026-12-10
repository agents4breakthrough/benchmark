#!/usr/bin/env python3
import sys

M = 8
out = []
for line in open(sys.argv[1]):
    v = [float(x) for x in line.split()]
    a = v[:M * M]
    b = v[M * M:]
    c = [0.0] * (M * M)
    for i in range(M):
        for j in range(M):
            s = 0.0
            for k in range(M):
                s += a[i * M + k] * b[k * M + j]
            c[i * M + j] = s
    out.append(" ".join("%.6f" % x for x in c))
sys.stdout.write("\n".join(out) + "\n")
