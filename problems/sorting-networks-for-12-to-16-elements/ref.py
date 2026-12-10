#!/usr/bin/env python3
import sys

n = int(open(sys.argv[1]).read().strip())
pairs = []
for _ in range(n):
    for i in range(n - 1):
        pairs.append((i, i + 1))
print(len(pairs))
for a, b in pairs:
    print(a, b)
