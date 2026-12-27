FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Create a non-root user for container security
RUN groupadd --system appgroup && useradd --system --gid appgroup --home /app appuser

# Install Python dependencies first for better Docker layer caching
COPY backend/requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy backend source, alembic config, and database migrations
COPY backend/app ./app
COPY backend/alembic.ini ./alembic.ini
COPY database/migrations /database/migrations

RUN chown -R appuser:appgroup /app /database
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
