#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs CSparse/SuiteSparse (Tim Davis, best known world code for SpMV,
Debian 13 package) on hidden seeded tests, portability check, fixed-flag
compile, geometric-mean timing, record beyond baseline X."""
import speedlib

speedlib.main()
