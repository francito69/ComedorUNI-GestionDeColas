"""
Orígenes que pueden leer respuestas de la API desde un navegador (escenario 5).

La app móvil usa fetch nativo y no envía Origin, así que CORS no la afecta: solo
importa para clientes de navegador, hoy Expo web en desarrollo (puerto 8081).
Por eso no hay comodín: la lista sale de CORS_ORIGINS, separada por comas, y
sin la variable se permite únicamente el origen de desarrollo.
"""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

ORIGENES_DESARROLLO = "http://localhost:8081"


def origenes_permitidos() -> list[str]:
    valor = os.getenv("CORS_ORIGINS") or ORIGENES_DESARROLLO  # vacía = sin configurar
    origenes = [o.strip().rstrip("/") for o in valor.split(",") if o.strip()]
    if "*" in origenes:
        raise ValueError("CORS_ORIGINS no admite '*': lista los orígenes permitidos")
    return origenes


def configurar_cors(app: FastAPI) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origenes_permitidos(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Authorization", "Content-Type", "If-None-Match", "ngrok-skip-browser-warning"],
    )
