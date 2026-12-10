#!/usr/bin/env python3
import math
import sys

x = [float(l) for l in open(sys.argv[1])]
mx = max(x)
ex = [math.exp(v - mx) for v in x]
z = sum(ex)
sys.stdout.write("\n".join("%.6f" % (e / z) for e in ex) + "\n")
