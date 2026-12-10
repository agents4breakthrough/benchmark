#!/usr/bin/env python3
import math
import sys

tok = open(sys.argv[1]).read().split()
n = int(tok[0])
d = int(tok[1])
vals = [float(x) for x in tok[2:]]
q = vals[0:n * d]
k = vals[n * d:2 * n * d]
v = vals[2 * n * d:3 * n * d]
att = []
for i in range(n):
    row = []
    for j in range(n):
        s = 0.0
        for t in range(d):
            s += q[i * d + t] * k[j * d + t]
        row.append(s)
    mx = max(row)
    ex = [math.exp(x - mx) for x in row]
    z = sum(ex)
    att.append([x / z for x in ex])
res = []
for i in range(n):
    for t in range(d):
        s = 0.0
        for j in range(n):
            s += att[i][j] * v[j * d + t]
        res.append("%.6f" % s)
sys.stdout.write(" ".join(res) + "\n")
