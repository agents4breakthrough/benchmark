#!/usr/bin/env python3
import sys

tok = open(sys.argv[1]).read().split()
C = int(tok[0])
N = int(tok[1])
sizes = [int(x) for x in tok[2:2 + N]]
order = sorted(range(N), key=lambda i: -sizes[i])
bins = []
for it in order:
    placed = False
    for b in bins:
        if b[0] + sizes[it] <= C:
            b[0] += sizes[it]
            b[1].append(it)
            placed = True
            break
    if not placed:
        bins.append([sizes[it], [it]])
print(len(bins))
for _, items in bins:
    print(len(items), " ".join(map(str, items)))
