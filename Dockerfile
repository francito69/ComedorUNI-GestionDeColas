# Backend del Comedor UNI (FastAPI). Se construye desde la raíz del repo:
#   docker compose up --build      |      podman compose up --build
# Imágenes con nombre completo (docker.io/library/...) para que Podman las
# resuelva igual que Docker, sin depender de registries de búsqueda.

# ── Etapa 1: construir ───────────────────────────────────────────────────────
# Instala las dependencias en un venv aislado. Esta etapa puede ensuciarse
# (caché de pip, herramientas de build): nada de eso llega a la imagen final.
FROM docker.io/library/python:3.12-slim AS build

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# El archivo de dependencias va ANTES que el código: esta capa solo se
# reconstruye si cambia requirements.txt. Editar un .py no vuelve a bajar
# TensorFlow (~600 MB); se reusa la capa cacheada.
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

# ── Etapa 2: ejecutar ────────────────────────────────────────────────────────
FROM docker.io/library/python:3.12-slim

# libgl1/libglib2.0-0: opencv-python (usado por deepface para detectar rostros)
# los necesita en tiempo de ejecución aunque no se use ninguna GUI.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Proceso sin privilegios: si alguien escapa de la app, no es root.
RUN useradd --create-home --uid 10001 app

COPY --from=build /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONIOENCODING=utf-8

WORKDIR /app
COPY --chown=app:app backend/ .
USER app

EXPOSE 8000

# Sin contraseñas ni .env adentro (ver .dockerignore): toda la configuración
# llega por variables de entorno desde compose.yaml.
# uvicorn toma la cantidad de procesos de WEB_CONCURRENCY (por defecto 1);
# backend/docker-compose.prod.yml la sube para la prueba de carga.
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
