# Image for the string-search verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc with fixed flags (-O3 -lm).
# Reference oracle = ripgrep (best known world code for literal search).
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc libc6-dev ripgrep ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py speedlib.py meta.json ./

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
