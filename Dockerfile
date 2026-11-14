# Etapa 1: instalar las dependencias en un entorno virtual aislado.
FROM docker.io/library/python:3.12-slim AS build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
# Primero solo requirements.txt: mientras no cambie, Docker reutiliza esta
# capa (la más pesada, con TensorFlow) aunque el código cambie.
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Etapa 2: ejecutar. Sin pip, sin caché de compilación, solo el entorno ya
# instalado y el código.
FROM docker.io/library/python:3.12-slim
# opencv (lo usa deepface) necesita estas librerías del sistema al ejecutarse.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY backend/src ./src
RUN useradd --create-home comedor
USER comedor
EXPOSE 8000
# Sin --reload (eso es solo para desarrollo). `exec` deja a uvicorn como
# proceso principal, así recibe la señal de `compose stop`.
CMD ["sh", "-c", "exec uvicorn src.main:app --host 0.0.0.0 --port 8000 --workers ${WORKERS:-1}"]
