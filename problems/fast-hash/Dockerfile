# Image for the fast-hash verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = XXH3 (xxhash).
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 gcc g++ libc6-dev libxxhash-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/* 

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py speedlib.py meta.json ./
COPY reference/xxh3_oracle.cpp /opt/ref/xxh3_oracle.cpp

# Submissions are compiled with the fixed flags (-O3 -lm, no -lxxhash), so they
# hash through the header-only XXH_INLINE_ALL build: the header must be present
# in the image (the demo payload and any submission include it from here).
RUN mkdir -p /opt/vendor && cp /usr/include/xxhash.h /opt/vendor/xxhash.h

RUN g++ -O3 -o /opt/ref/ref_oracle /opt/ref/xxh3_oracle.cpp -lxxhash

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
