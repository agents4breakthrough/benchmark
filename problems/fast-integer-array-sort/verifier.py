#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs std::sort (libstdc++ introsort, system g++ of Debian 13, best
known world code for general-purpose sorting) on hidden seeded tests,
portability check, fixed-flag compile, geometric-mean timing, record beyond
baseline X."""

import speedlib

speedlib.main()
