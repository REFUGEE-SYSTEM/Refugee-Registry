FROM python:3.12-slim

RUN pip install --no-cache-dir psycopg2-binary

WORKDIR /app
COPY scripts/sync_pbms_programs.py /app/sync_pbms_programs.py

ENV PYTHONUNBUFFERED=1
CMD ["python3", "/app/sync_pbms_programs.py"]
