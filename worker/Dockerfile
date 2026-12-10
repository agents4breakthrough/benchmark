# Verification worker image. Build context = repo root (see docker-compose.yml).
# Runs ONLY on the VPS: it drives the host's Docker daemon (mounted socket) to
# build/run the per-problem verifier images on demand.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# The worker drives the HOST's Docker daemon through the mounted socket, so the
# image only needs the docker CLI (static binary), not a daemon.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && curl -fsSL https://download.docker.com/linux/static/stable/x86_64/docker-27.5.1.tgz -o /tmp/docker.tgz \
    && tar -xzf /tmp/docker.tgz -C /tmp docker/docker \
    && mv /tmp/docker/docker /usr/local/bin/docker \
    && rm -rf /tmp/docker.tgz /tmp/docker /var/lib/apt/lists/*

COPY worker/requirements.txt ./worker/requirements.txt
RUN pip install --no-cache-dir -r worker/requirements.txt

COPY common/ ./common/
COPY worker/ ./worker/
COPY problems/ ./problems/
# Versioned official speed baselines X (decision of 2026-12-09): LOADED before
# every verification, never re-measured.
COPY benchmarks/ ./benchmarks/

CMD ["python", "-m", "worker.worker"]
