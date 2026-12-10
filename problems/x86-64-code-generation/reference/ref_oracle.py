#!/usr/bin/env python3
"""Correctness + timing oracle for x86-64-code-generation: drives the recordman
compiler — LLVM/clang (apt clang on Debian 13) with fixed flags `clang -O2 -c`
— over every C source of the corpus. Prints NOTHING on success; throughput =
corpus bytes compiled per second.

Input: container file, repeated records (little-endian) until EOF:
    u32 name_len | name bytes | u64 src_len | src bytes
"""

import os
import struct
import subprocess
import sys
import tempfile


def main():
    if len(sys.argv) < 2:
        return 2
    with open(sys.argv[1], "rb") as f:
        data = f.read()
    off = 0
    with tempfile.TemporaryDirectory(prefix="a4b-codegen-") as d:
        files = []
        while off + 4 <= len(data):
            (nl,) = struct.unpack_from("<I", data, off)
            off += 4
            if off + nl + 8 > len(data):
                break
            name = data[off:off + nl].decode("utf-8", "replace")
            off += nl
            (sl,) = struct.unpack_from("<Q", data, off)
            off += 8
            if off + sl > len(data):
                break
            src = data[off:off + sl]
            off += sl
            if not name.endswith(".c"):
                name += ".c"
            p = os.path.join(d, name)
            with open(p, "wb") as f:
                f.write(src)
            files.append(p)
        if files:
            r = subprocess.run(["clang", "-O2", "-c"] + files, cwd=d)
            if r.returncode != 0:
                return r.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
