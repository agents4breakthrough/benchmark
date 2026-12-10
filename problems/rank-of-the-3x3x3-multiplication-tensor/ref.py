#!/usr/bin/env python3
import sys

n = int(open(sys.argv[1]).read().strip())
n2 = n * n
print(n ** 3)
for p in range(n):
    for j in range(n):
        for q in range(n):
            a = [0] * n2
            a[p * n + j] = 1
            b = [0] * n2
            b[j * n + q] = 1
            c = [0] * n2
            c[p * n + q] = 1
            print(" ".join(map(str, a)))
            print(" ".join(map(str, b)))
            print(" ".join(map(str, c)))
