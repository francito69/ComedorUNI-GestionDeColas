from dotenv import load_dotenv
load_dotenv()

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .modules.auth.router import router as auth_router
from .modules.menu.router import router as menu_router
from .modules.queues.router import router as queue_router
from .modules.config.router import router as config_router
from .modules.queues.worker import inactivity_worker
from .modules.queues.service import ensure_turno_dia_hoy
from .modules.notifications.consumer import start as start_m4
from .modules.tracking.consumer import start as start_m5


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        ensure_turno_dia_hoy()
    except Exception as e:
        print(f"[Setup] Error creando turno_dia: {e}")
    asyncio.create_task(inactivity_worker())
    try:
        await start_m4()
        await start_m5()
        print("[App] Consumers RabbitMQ iniciados")
    except Exception as e:
        print(f"[App] RabbitMQ no disponible, consumers no iniciados: {e}")
    yield


app = FastAPI(title="SW603 — Sistema de Comedor UNI", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/ping")
def ping():
    return {"status": "ok", "message": "Backend SW603 conectado correctamente"}


app.include_router(auth_router)
app.include_router(menu_router)
app.include_router(queue_router)
app.include_router(config_router)
