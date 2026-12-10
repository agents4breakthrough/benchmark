# Image for the b-tree-database-index verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc with fixed flags (-O3).
# Reference oracle = SQLite's B+ tree index (official SQLite, apt libsqlite3-dev
# on Debian 13) — the recordman database index. Exact versions pinned in
# /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev libsqlite3-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN { echo "recordman: SQLite B+ tree index (official SQLite, apt libsqlite3-dev on debian:13-slim)"; \
      echo -n "libsqlite3-dev "; dpkg-query -W -f='${Version}' libsqlite3-dev; echo; \
      echo -n "libsqlite3-0 "; dpkg-query -W -f='${Version}' libsqlite3-0; echo; \
      echo -n "gcc "; gcc -dumpfullversion; \
    } > /opt/reference_commit.txt

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/btree_oracle.c /opt/ref/btree_oracle.c

RUN gcc -O3 -o /opt/ref/ref_oracle /opt/ref/btree_oracle.c -lsqlite3

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
