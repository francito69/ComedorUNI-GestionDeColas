# Etapa 1: instalar dependencias antes de copiar el codigo.
FROM docker.io/library/python:3.12-slim AS build
WORKDIR /build
RUN python -m venv /opt/venv
COPY backend/requirements.txt .
RUN /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# Etapa 2: entorno de ejecucion.
FROM docker.io/library/python:3.12-slim AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY backend/ .
EXPOSE 8000
CMD ["python", "run.py"]
