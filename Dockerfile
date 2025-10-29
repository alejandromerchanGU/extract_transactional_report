# ===== Base =====
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=America/Bogota

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# Usuario no root
RUN useradd -ms /bin/bash appuser
WORKDIR /app

# Requisitos primero (mejor caché)
COPY --chown=appuser:appuser requirements.txt /app/requirements.txt
RUN python -m venv /opt/venv && . /opt/venv/bin/activate \
    && pip install --upgrade pip \
    && pip install -r /app/requirements.txt
ENV PATH="/opt/venv/bin:$PATH"

# --- COPIA TODO EL CÓDIGO (incluye aws_client_manager.py) ---
COPY --chown=appuser:appuser . /app

# Asegura que Python vea /app como raíz de módulos
ENV PYTHONPATH="/app:${PYTHONPATH}"

USER appuser

ENTRYPOINT ["python", "-u", "/app/main.py"]
