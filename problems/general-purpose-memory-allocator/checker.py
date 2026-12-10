#!/usr/bin/env python3
import bisect
import json
import sys

tok = open(sys.argv[1]).read().split()
arena = int(tok[0])
outs = open(sys.argv[2]).read().split()
starts = []  # sorted live block starts
ends = {}    # start -> end
allocs = {}  # alloc id -> start
valid = True
i = 1
out_idx = 0
ai = 0
while i < len(tok):
    if tok[i] == "a":
        size = int(tok[i + 1])
        i += 2
        addr = outs[out_idx]
        out_idx += 1
        if addr != "FAIL":
            a = int(addr)
            if a < 0 or a + size > arena:
                valid = False
            k = bisect.bisect_right(starts, a)
            if k > 0 and ends[starts[k - 1]] > a:
                valid = False  # overlaps predecessor
            if k < len(starts) and starts[k] < a + size:
                valid = False  # overlaps successor
            if valid:
                bisect.insort(starts, a)
                ends[a] = a + size
                allocs[ai] = a
        ai += 1
    else:
        fid = int(tok[i + 1])
        i += 2
        if fid in allocs:
            a = allocs.pop(fid)
            if a in ends:
                starts.remove(a)
                del ends[a]
print(json.dumps({"valid": valid and out_idx == ai, "score": None}))
