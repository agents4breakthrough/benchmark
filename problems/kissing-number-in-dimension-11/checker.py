#!/usr/bin/env python3
import json
import math
import sys

d = int(open(sys.argv[1]).read().strip())
tok = open(sys.argv[2]).read().split()
k = int(tok[0])
vecs = []
idx = 1
for _ in range(k):
    vecs.append([float(x) for x in tok[idx:idx + d]])
    idx += d
valid = True
for v in vecs:
    nrm = math.sqrt(sum(x * x for x in v))
    if abs(nrm - 1.0) > 1e-6:
        valid = False
for i in range(k):
    for j in range(i + 1, k):
        dot = sum(a * b for a, b in zip(vecs[i], vecs[j]))
        if dot > 0.5 + 1e-9:
            valid = False
print(json.dumps({"valid": valid, "score": k if valid else None}))
