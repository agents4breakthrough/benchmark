#!/usr/bin/env python3
import sys

tok = open(sys.argv[1]).read().split()
m = int(tok[0])
n = int(tok[1])
dur = [int(x) for x in tok[2:2 + n]]
order = sorted(range(n), key=lambda t: -dur[t])
loads = [0] * m
assign = [0] * n
for t in order:
    k = min(range(m), key=lambda j: loads[j])
    assign[t] = k
    loads[k] += dur[t]
sys.stdout.write("\n".join(map(str, assign)) + "\n")
