#!/usr/bin/env python3
import sys

tok = open(sys.argv[1]).read().split()
n = int(tok[0])
vals = [int(x) for x in tok[1:]]
a = vals[:n * n]
b = vals[n * n:]
out = []
for i in range(n):
    row = []
    for j in range(n):
        s = 0
        for k in range(n):
            s += a[i * n + k] * b[k * n + j]
        row.append(str(s))
    out.append(" ".join(row))
sys.stdout.write("\n".join(out) + "\n")
