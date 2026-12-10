#!/usr/bin/env python3
import sys

tok = open(sys.argv[1]).read().split()
T = int(tok[0])
n = int(tok[1])
i = 2
out = []
for _ in range(T):
    vals = [float(x) for x in tok[i:i + 2 * n * n]]
    i += 2 * n * n
    a = vals[:n * n]
    b = vals[n * n:]
    c = [0.0] * (n * n)
    for p in range(n):
        for q in range(n):
            s = 0.0
            for k in range(n):
                s += a[p * n + k] * b[k * n + q]
            c[p * n + q] = s
    out.append(" ".join("%.6f" % x for x in c))
sys.stdout.write("\n".join(out) + "\n")
