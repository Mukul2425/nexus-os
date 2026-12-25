FROM python:3.14-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ANONYMIZED_TELEMETRY=false
WORKDIR /srv
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY app app
COPY migrations migrations
COPY alembic.ini storage.py ./
RUN useradd --uid 10001 --create-home nexus && mkdir /data logs && chown nexus:nexus /data logs
USER nexus
CMD ["sh", "-ec", "mkdir -p /data/workspace && python -m alembic upgrade head && exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log"]
