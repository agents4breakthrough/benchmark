#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs FFTW (libfftw3, best known world code for the DFT, Debian 13
package) on hidden seeded tests, portability check, fixed-flag compile,
geometric-mean timing, record beyond baseline X."""
import speedlib

speedlib.main()
