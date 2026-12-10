# Image for the regular-expression-search verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, g++ -O3. Reference oracle = RE2 (Google).
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev libre2-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/re2_oracle.cpp /opt/ref/re2_oracle.cpp

RUN g++ -O3 -std=c++17 -o /opt/ref/ref_oracle /opt/ref/re2_oracle.cpp -lre2

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
