# Image for the memory-copy-memcpy verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = glibc memcpy
# (the AVX-512 optimized memcpy shipping with Debian 13).
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py speedlib.py meta.json ./
COPY reference/memcpy_oracle.cpp /opt/ref/memcpy_oracle.cpp

RUN g++ -O3 -o /opt/ref/ref_oracle /opt/ref/memcpy_oracle.cpp

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
