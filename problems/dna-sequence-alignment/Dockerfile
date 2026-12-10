# Image for the dna-sequence-alignment verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = minimap2 (lh3),
# the best known world code for DNA read alignment, cloned PINNED on release
# tag v2.31 at image build time on the VPS; `git rev-parse HEAD` is written to
# /opt/reference_commit.txt. The oracle binary wraps the minimap2 executable.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev make git zlib1g-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch v2.31 https://github.com/lh3/minimap2 /opt/minimap2 \
 && git -C /opt/minimap2 rev-parse HEAD > /opt/reference_commit.txt \
 && make -C /opt/minimap2 -j"$(nproc)"

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py speedlib.py meta.json ./
COPY reference/dna_oracle.cpp /opt/ref/dna_oracle.cpp

RUN g++ -O3 -std=c++17 -o /opt/ref/ref_oracle /opt/ref/dna_oracle.cpp

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
