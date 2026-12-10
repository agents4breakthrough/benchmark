# Image for the sha-256-hashing verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = OpenSSL SHA-256
# (Intel SHA-NI hardware extensions) via the system OpenSSL of Debian 13.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev libssl-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py speedlib.py meta.json ./
COPY reference/sha256_oracle.cpp /opt/ref/sha256_oracle.cpp

RUN g++ -O3 -o /opt/ref/ref_oracle /opt/ref/sha256_oracle.cpp -lcrypto

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
