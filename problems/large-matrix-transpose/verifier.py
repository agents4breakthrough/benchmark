#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs numpy.T (apt python3-numpy, best known world code for matrix
transpose) on hidden seeded tests, portability check, fixed-flag compile,
geometric-mean timing, record beyond baseline X."""
import speedlib

speedlib.main()
