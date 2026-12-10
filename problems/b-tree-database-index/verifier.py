#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1) — all protocol in speedlib.py:
correctness vs SQLite's B+ tree (official SQLite, libsqlite3-dev, best known
world code for database indexes) on hidden seeded tests, portability check,
fixed-flag compile, geometric-mean timing, record beyond baseline X."""

import speedlib

speedlib.main()
