#!/usr/bin/env python3
import sys

for line in open(sys.argv[1]):
    a, b, c, d, e, f, g, h = map(float, line.split())
    print(f'{a*e + b*g:.6f} {a*f + b*h:.6f} {c*e + d*g:.6f} {c*f + d*h:.6f}')
