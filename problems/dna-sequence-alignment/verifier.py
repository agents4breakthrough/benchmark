#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs minimap2 (lh3, best known world code for DNA alignment, pinned
release v2.31 compiled in the image) on hidden seeded tests, portability check,
fixed-flag compile, geometric-mean timing, record beyond baseline X."""
import speedlib

speedlib.main()
