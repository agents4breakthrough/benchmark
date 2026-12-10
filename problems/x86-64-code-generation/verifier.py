#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs LLVM/clang -O2 (apt clang on Debian 13, recordman x86-64 code
generator) on hidden seeded tests, portability check, fixed-flag compile,
geometric-mean timing, record beyond baseline X."""

import speedlib

speedlib.main()
