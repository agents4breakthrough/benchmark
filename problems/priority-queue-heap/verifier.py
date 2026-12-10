#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs std::priority_queue (libstdc++ binary heap, system g++ of
Debian 13, best known world code for a priority queue) on hidden seeded tests,
portability check, fixed-flag compile, geometric-mean timing, record beyond
baseline X."""

import speedlib

speedlib.main()
