#!/usr/bin/env python3
"""Reference for json-parse, in two modes (argv[2]):

  time    -> parse with simdjson only; this is what the verifier TIMES
             (pysimdjson returns custom Array/Object types, not stdlib objects,
             so we do not json.dumps() its result).
  digest  -> parse with the stdlib json and print the canonical sha256; this is
             the correctness oracle. simdjson is spec-compliant, so on the
             hidden corpus (ints, strings, bools, null) both parses agree.

Run as: python ref_parse.py <json_file> [time|digest]
"""

import hashlib
import json
import sys

import simdjson


def main() -> None:
    path = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "digest"
    with open(path, "rb") as f:
        data = f.read()
    if mode == "time":
        parsed = simdjson.Parser().parse(data)
        print(len(parsed) if hasattr(parsed, "__len__") else len(data))
        return
    plain = json.loads(data)
    canonical = json.dumps(plain, sort_keys=True, separators=(",", ":")).encode("utf-8")
    print(hashlib.sha256(canonical).hexdigest())


if __name__ == "__main__":
    main()
