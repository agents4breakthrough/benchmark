# Image for the integer-to-text-itoa verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, g++ -O3. Reference oracle = std::to_chars
# for integers (libstdc++ of the system g++, the best known world code for
# itoa); `gcc -dumpfullversion` is recorded in /opt/reference_commit.txt.
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev ca-certificates \
    && gcc -dumpfullversion > /opt/reference_commit.txt \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py speedlib.py meta.json ./
COPY reference/itoa_oracle.cpp /opt/ref/itoa_oracle.cpp

RUN g++ -O3 -std=c++17 -o /opt/ref/ref_oracle /opt/ref/itoa_oracle.cpp

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
