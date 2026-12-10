#!/usr/bin/env python3
import hashlib
import sys

d = open(sys.argv[1], "rb").read()
print(hashlib.sha256(d).hexdigest())
