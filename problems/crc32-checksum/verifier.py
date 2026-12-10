#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs zlib crc32 (SSE4.2) on hidden seeded tests, portability check,
fixed-flag compile, geometric-mean timing, record beyond baseline X."""
import speedlib

speedlib.main()
