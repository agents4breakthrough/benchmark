#!/usr/bin/env python3
"""Speed-problem verifier (Reference Machine v1). All the protocol lives in
speedlib.py (copy of common/speed_verifier.py): correctness vs the external
reference oracle (simdutf, compiled in this image) on hidden seeded tests,
portability check, fixed-flag compile (-O3 -lm), geometric-mean timing on the
official corpus, record only beyond the official baseline X."""
import speedlib

speedlib.main()
