# Image for the crc32-checksum verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = zlib crc32
# (hardware SSE4.2 folding on x86) via the system zlib of Debian 13.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev zlib1g-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py speedlib.py meta.json ./
COPY reference/crc32_oracle.cpp /opt/ref/crc32_oracle.cpp

RUN g++ -O3 -o /opt/ref/ref_oracle /opt/ref/crc32_oracle.cpp -lz

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
