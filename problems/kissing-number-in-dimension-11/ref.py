#!/usr/bin/env python3
import sys

d = int(open(sys.argv[1]).read().strip())
print(2)
v1 = ["1.0"] + ["0.0"] * (d - 1)
v2 = ["-1.0"] + ["0.0"] * (d - 1)
print(" ".join(v1))
print(" ".join(v2))
