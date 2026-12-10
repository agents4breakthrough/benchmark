#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs GMP mpz_mul (Schönhage-Strassen FFT, official GMP, best known
world code for big-integer multiplication) on hidden seeded tests, portability
check, fixed-flag compile, geometric-mean timing, record beyond baseline X."""

import speedlib

speedlib.main()
