FROM node:24-bookworm-slim AS frontend-builder

WORKDIR /build/frontend

COPY frontend/package.json frontend/package-lock.json ./

RUN npm ci

COPY frontend/ ./

RUN npm run build


FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY backend/requirements.txt /tmp/requirements.txt

RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

RUN groupadd --system onething \
    && useradd --system --gid onething onething

COPY --chown=onething:onething backend/app/ /app/backend/app/

COPY --chown=onething:onething fixtures/ /app/fixtures/

COPY --from=frontend-builder \
    --chown=onething:onething \
    /build/frontend/dist/ /app/frontend/dist/

WORKDIR /app/backend

USER onething

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

CMD ["python", "-m", "uvicorn", "app.production:app", "--host", "0.0.0.0", "--port", "8000"]