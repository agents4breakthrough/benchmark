#!/usr/bin/env python3
import sys
import zlib

d = open(sys.argv[1], "rb").read()
sys.stdout.buffer.write(zlib.compress(d, 6))
