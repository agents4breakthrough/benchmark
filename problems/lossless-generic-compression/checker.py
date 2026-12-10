#!/usr/bin/env python3
import json
import sys
import zlib

data = open(sys.argv[1], "rb").read()
comp = open(sys.argv[2], "rb").read()
try:
    ok = zlib.decompress(comp) == data
except Exception:
    ok = False
print(json.dumps({"valid": ok, "score": None}))
