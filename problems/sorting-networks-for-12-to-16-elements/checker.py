#!/usr/bin/env python3
import json
import sys

n = int(open(sys.argv[1]).read().strip())
tok = open(sys.argv[2]).read().split()
m = int(tok[0])
pairs = []
idx = 1
valid = True
for _ in range(m):
    a = int(tok[idx])
    b = int(tok[idx + 1])
    idx += 2
    if not (0 <= a < b < n):
        valid = False
    pairs.append((a, b))


def apply_net(vec):
    v = list(vec)
    for a, b in pairs:
        if v[a] > v[b]:
            v[a], v[b] = v[b], v[a]
    return v


if valid:
    for x in range(1 << n):
        bits = [(x >> i) & 1 for i in range(n)]
        if apply_net(bits) != sorted(bits):
            valid = False
            break
print(json.dumps({"valid": valid, "score": m if valid else None}))
