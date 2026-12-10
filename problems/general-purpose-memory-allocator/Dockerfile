# Image for the general-purpose-memory-allocator verifier. Built and run ONLY
# on the VPS. Reference Machine v1: Debian 13, gcc with fixed flags (-O3).
# Reference oracle = mimalloc (Microsoft), official repo, apt libmimalloc-dev
# on Debian 13 — the best known world code general-purpose allocator. Exact
# versions pinned in /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev libmimalloc-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN { echo "recordman: mimalloc (Microsoft), apt libmimalloc-dev on debian:13-slim"; \
      echo -n "libmimalloc-dev "; dpkg-query -W -f='${Version}' libmimalloc-dev; echo; \
      echo -n "libmimalloc3 "; dpkg-query -W -f='${Version}' libmimalloc3 2>/dev/null || true; echo; \
      echo -n "gcc "; gcc -dumpfullversion; \
    } > /opt/reference_commit.txt

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/alloc_oracle.c /opt/ref/alloc_oracle.c

RUN gcc -O3 -o /opt/ref/ref_oracle /opt/ref/alloc_oracle.c -lmimalloc

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
