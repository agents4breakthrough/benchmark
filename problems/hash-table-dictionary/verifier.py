#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs absl::flat_hash_map (Google SwissTable, abseil-cpp, best known
world code for hash tables) on hidden seeded tests, portability check,
fixed-flag compile, geometric-mean timing, record beyond baseline X."""

import speedlib

speedlib.main()
