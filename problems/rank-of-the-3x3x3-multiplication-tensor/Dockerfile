# Image for the rank-of-the-3x3x3-multiplication-tensor verifier. Built and run ONLY on the VPS.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir numpy

WORKDIR /opt/verifier
COPY verifier.py gen_tests.py ref.py meta.json ./
COPY checker.py ./
ENTRYPOINT ["python", "/opt/verifier/verifier.py"]
