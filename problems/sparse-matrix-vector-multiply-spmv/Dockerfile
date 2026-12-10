# Image for the sparse-matrix-vector-multiply-spmv verifier. Built and run
# ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = CSparse
# (SuiteSparse, Tim Davis; apt libsuitesparse-dev, the best known world code
# for SpMV); the pinned package version is recorded in
# /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev libsuitesparse-dev ca-certificates \
    && dpkg-query -W -f='suitesparse ${Version}\n' libsuitesparse-dev libcxsparse4 > /opt/reference_commit.txt \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/spmv_oracle.cpp /opt/ref/spmv_oracle.cpp

RUN g++ -O3 -o /opt/ref/ref_oracle /opt/ref/spmv_oracle.cpp -lcxsparse -lsuitesparseconfig -lm

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
