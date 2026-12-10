#!/usr/bin/env python3
import json
import sys

first = open(sys.argv[1]).read().split()
C = int(first[0])
N = int(first[1])
sizes = [int(x) for x in first[2:2 + N]]
tok = open(sys.argv[2]).read().split()
m = int(tok[0])
idx = 1
seen = set()
valid = True
for _ in range(m):
    cnt = int(tok[idx])
    idx += 1
    s = 0
    for _ in range(cnt):
        it = int(tok[idx])
        idx += 1
        if it in seen or not (0 <= it < N):
            valid = False
        seen.add(it)
        s += sizes[it]
    if s > C:
        valid = False
if len(seen) != N:
    valid = False
print(json.dumps({"valid": valid, "score": m if valid else None}))
