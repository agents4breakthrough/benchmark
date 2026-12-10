#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs Ryu (ulfjack/ryu, pinned tag v2.0 compiled in the image, best
known world code for float-to-text) on hidden seeded tests, portability check,
fixed-flag compile, geometric-mean timing, record beyond baseline X."""
import speedlib

speedlib.main()
