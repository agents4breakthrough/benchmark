#!/usr/bin/env python3
import sys
import zlib

d = open(sys.argv[1], 'rb').read()
print(format(zlib.crc32(d) & 0xFFFFFFFF, '08x'))
