#!/usr/bin/env python3
import json
import sys

n = int(open(sys.argv[1]).read().strip())
tok = open(sys.argv[2]).read().split()
k = int(tok[0])
vecs = []
idx = 1
valid = True
for _ in range(k):
    v = [int(x) for x in tok[idx:idx + n]]
    idx += n
    if any(x not in (0, 1, 2) for x in v):
        valid = False
    vecs.append(v)
if valid:
    for i in range(k):
        for j in range(i, k):
            for l in range(j, k):
                if i == j == l:
                    continue
                if all((vecs[i][t] + vecs[j][t] + vecs[l][t]) % 3 == 0 for t in range(n)):
                    valid = False
print(json.dumps({"valid": valid, "score": k if valid else None}))
