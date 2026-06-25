# syntax=docker/dockerfile:1

# ---- Stage 1: build the React SPA -----------------------------------------
FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build          # -> /app/frontend/dist (base "/static/")

# ---- Stage 2: Python application ------------------------------------------
FROM python:3.12-slim AS app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

# WeasyPrint native libraries (Pango/Cairo/GDK-Pixbuf + glib/ffi) and fonts.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libglib2.0-0 libpango-1.0-0 libpangocairo-1.0-0 libpangoft2-1.0-0 \
        libcairo2 libgdk-pixbuf-2.0-0 libffi8 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .
# Bring in the SPA bundle built in stage 1 so collectstatic can gather it.
COPY --from=frontend /app/frontend/dist ./frontend/dist
RUN pip install --no-cache-dir .

EXPOSE 8000
ENTRYPOINT ["/app/docker/entrypoint.sh"]
