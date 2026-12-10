#!/usr/bin/env python3
import sys

sys.stdout.buffer.write(open(sys.argv[1], "rb").read())
