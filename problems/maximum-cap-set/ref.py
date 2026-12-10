#!/usr/bin/env python3
import sys

n = int(open(sys.argv[1]).read().strip())
print(n)
for i in range(n):
    v = [0] * n
    v[i] = 1
    print(" ".join(map(str, v)))
