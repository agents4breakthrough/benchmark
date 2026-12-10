# Image for the json-parse verifier. Built and run ONLY on the VPS.
# Reference Machine v1: Debian 13, gcc -O3. Reference oracle = simdjson (pysimdjson).
FROM debian:13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip gcc libc6-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --break-system-packages pysimdjson

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py gen_corpus.py ref_parse.py speedlib.py meta.json ./

ENTRYPOINT ["python3", "/opt/verifier/verifier.py"]
