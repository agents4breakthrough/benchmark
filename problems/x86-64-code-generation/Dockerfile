# Image for the x86-64-code-generation verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13. Reference oracle = LLVM/clang (official LLVM,
# apt clang on Debian 13), driven with fixed flags `clang -O2 -c` over the
# corpus of C source files — the recordman x86-64 code generator. Exact version
# pinned in /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev clang ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN { echo "recordman: LLVM/clang x86-64 code generator (apt clang on debian:13-slim), fixed flags: clang -O2 -c"; \
      echo -n "clang "; dpkg-query -W -f='${Version}' clang; echo; \
      clang --version | head -1; \
      echo -n "gcc "; gcc -dumpfullversion; \
    } > /opt/reference_commit.txt

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/ref_oracle.py /opt/ref/ref_oracle.py

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
