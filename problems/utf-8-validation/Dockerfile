# Image for the utf-8-validation verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, g++ with fixed flags (-O3).
# The reference oracle is the best known world code for UTF-8 validation:
# simdutf (Lemire), cloned PINNED on tag v9.5.1 at image build time on the VPS.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch v9.5.1 https://github.com/simdutf/simdutf /opt/simdutf \
 && git -C /opt/simdutf rev-parse HEAD > /opt/reference_commit.txt \
 && python3 /opt/simdutf/singleheader/amalgamate.py

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/ref_check.cpp /opt/ref/ref_check.cpp

RUN g++ -O3 -std=c++20 -I/opt/simdutf/singleheader -o /opt/ref/ref_check \
    /opt/ref/ref_check.cpp /opt/simdutf/singleheader/simdutf.cpp

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
