# Image for the large-matrix-multiplication-on-gpu verifier. Built and run ONLY on the VPS.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py ref.py meta.json ./
ENTRYPOINT ["python", "/opt/verifier/verifier.py"]
