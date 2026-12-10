# Image for the suffix-array-construction verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = libdivsufsort
# (Yuta Mori's divsufsort, the reference suffix-array builder shipped by Debian,
# package libdivsufsort-dev); its exact version is recorded in
# /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev ca-certificates libdivsufsort-dev \
    && dpkg-query -W -f='divsufsort ${Version}\n' libdivsufsort-dev > /opt/reference_commit.txt \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/sa_oracle.c /opt/ref/sa_oracle.c

RUN gcc -O3 -o /opt/ref/ref_oracle /opt/ref/sa_oracle.c -ldivsufsort

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
