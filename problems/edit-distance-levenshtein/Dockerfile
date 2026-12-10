# Image for the edit-distance-levenshtein verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = edlib (Martin
# Sosic's bit-parallel Myers, the recordman implementation for unit-cost
# Levenshtein distance), Debian package libedlib-dev; its exact version is
# recorded in /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev ca-certificates libedlib-dev \
    && dpkg-query -W -f='edlib ${Version}\n' libedlib-dev > /opt/reference_commit.txt \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/edlib_oracle.c /opt/ref/edlib_oracle.c

RUN gcc -O3 -o /opt/ref/ref_oracle /opt/ref/edlib_oracle.c -ledlib

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
