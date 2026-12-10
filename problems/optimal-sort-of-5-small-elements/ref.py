#!/usr/bin/env python3
import sys

for line in open(sys.argv[1]):
    print(' '.join(str(x) for x in sorted(map(int, line.split()))))
