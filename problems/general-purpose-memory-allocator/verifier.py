#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs mimalloc (Microsoft, libmimalloc-dev, best known world code
general-purpose allocator) on hidden seeded tests, portability check,
fixed-flag compile, geometric-mean timing, record beyond baseline X."""

import speedlib

speedlib.main()
