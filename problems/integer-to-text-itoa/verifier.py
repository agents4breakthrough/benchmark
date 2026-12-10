#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs std::to_chars (libstdc++ of the system g++ on Debian 13, best
known world code for integer-to-text) on hidden seeded tests, portability
check, fixed-flag compile, geometric-mean timing, record beyond baseline X."""
import speedlib

speedlib.main()
