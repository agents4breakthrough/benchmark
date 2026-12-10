#!/usr/bin/env python3
import json
import sys

tok = open(sys.argv[1]).read().split()
m = int(tok[0])
n = int(tok[1])
dur = [float(x) for x in tok[2:2 + n]]
toks = open(sys.argv[2]).read().split()
valid = len(toks) == n
loads = [0.0] * m
if valid:
    for t in range(n):
        mach = int(toks[t])
        if not (0 <= mach < m):
            valid = False
            break
        loads[mach] += dur[t]
if valid:
    makespan = max(loads)
    order = sorted(range(n), key=lambda t: -dur[t])
    bl = [0.0] * m
    for t in order:
        k = min(range(m), key=lambda j: bl[j])
        bl[k] += dur[t]
    lpt = max(bl)
    print(json.dumps({"valid": True, "score": (lpt / makespan) if makespan > 0 else 1.0}))
else:
    print(json.dumps({"valid": False, "score": None}))
