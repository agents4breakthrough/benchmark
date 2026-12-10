# API service image. Build context = repo root (see docker-compose.yml).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY api/requirements.txt ./api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt

COPY common/ ./common/
COPY api/ ./api/
COPY problems/ ./problems/
# Versioned official speed baselines X (decision of 2026-12-09): LOADED at
# startup and by every verification, never re-measured.
COPY benchmarks/ ./benchmarks/
COPY join.txt ./join.txt
# Daily purge job (scripts/purge_submissions.py), run by a4b-purge.timer on the machine.
COPY scripts/purge_submissions.py ./scripts/purge_submissions.py

EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
