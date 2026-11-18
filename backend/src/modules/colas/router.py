import asyncio
from datetime import datetime

from fastapi import APIRouter, Body, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from ...shared.db import db_conn
from ...shared.rabbitmq import publish
from ...shared.ws_bus import publish_to_session
from ..identidad.redis_store import get_session
from .reasignacion import llamar_siguiente
from .manager import active_service_manager, manager
from .schemas import (
    ConfirmRequest, ConfirmResponse,
    JoinQueueRequest, JoinQueueResponse,
    TurnoStatusResponse,
)
from .service import (
    active_service_payload,
    cancelar_turno,
    confirmar_turno,
    get_raciones_max_turno_dia,
    get_turno_activo_por_codigo,
    crear_turno,
    get_estudiante_id,
    get_turno_dia_id,
    get_turno_actual,
    get_turno_by_codigo,
    get_turno_dia_activo,
    get_turno_dia_activo_por_tipo,
    get_turnos_dia_activos,
    get_turno_hoy_por_codigo,
    posicion_en_cola,
    raciones_usadas,
    save_push_token,
    turno_asignado_de,
    turno_existente,
)

router = APIRouter(prefix="/queue", tags=["queue"])


def _require_session(sid: str) -> dict:
    session = get_session(sid)
    if not session:
        raise HTTPException(status_code=401, detail="Sesión inválida o expirada")
    return session


def _now() -> str:
    return datetime.now().isoformat()


# ── Push token ───────────────────────────────────────────────────────────────

class PushTokenRequest(BaseModel):
    sid: str
    push_token: str

@router.get("/active-service")
def active_service():
    """Retorna todos los turnos activos en este momento (público, sin autenticación)."""
    return active_service_payload()


@router.post("/register-push-token")
def register_push_token(data: PushTokenRequest = Body(...)):
    session = _require_session(data.sid)
    save_push_token(session["codigo"], data.push_token)
    return {"status": "ok"}


# ── Cola ─────────────────────────────────────────────────────────────────────

# Los endpoints async hacen su trabajo de BD en un hilo (asyncio.to_thread):
# psycopg2 es síncrono, y llamarlo directo dentro de un `async def` bloquea el
# event loop del proceso entero. Medido en el Lab 11 (docs/resiliencia.md): con
# Postgres caído, hasta /ping se colgaba 30 s porque cada /join congelaba el loop.

@router.post("/join", response_model=JoinQueueResponse)
async def join_queue(data: JoinQueueRequest = Body(...)):
    respuesta, evento = await asyncio.to_thread(_unirse_a_la_cola, data)
    # M5: registrar encolamiento. El turno ya está guardado: si RabbitMQ no
    # responde, publish() lo deja pendiente y la respuesta no espera.
    await publish("turno.encolado", evento)
    return respuesta


def _unirse_a_la_cola(data: JoinQueueRequest) -> tuple[JoinQueueResponse, dict]:
    session  = _require_session(data.sid)
    codigo   = session["codigo"]

    turno_dia = get_turno_dia_activo_por_tipo(data.tipo)
    if not turno_dia:
        raise HTTPException(status_code=400, detail=f"No hay turno '{data.tipo}' activo en este horario")

    estudiante_id = get_estudiante_id(codigo)
    if not estudiante_id:
        raise HTTPException(status_code=404, detail="Estudiante no registrado en la base de datos")

    turno_dia_id = get_turno_dia_id(turno_dia["config_id"])
    if not turno_dia_id:
        raise HTTPException(status_code=503, detail="El turno de hoy aún no fue habilitado por el administrador")

    existente = turno_existente(estudiante_id, turno_dia_id)
    if existente:
        raise HTTPException(
            status_code=409,
            detail=f"Ya tienes el turno #{existente['numero_turno']} ({existente['estado']})"
        )

    restantes = turno_dia["raciones_max"] - raciones_usadas(turno_dia_id)
    if restantes <= 0:
        raise HTTPException(status_code=400, detail="Se agotaron las raciones para este turno")


    numero = crear_turno(estudiante_id, turno_dia_id)
    posicion = posicion_en_cola(turno_dia_id, numero)

    evento = {
        "evento":        "turno.encolado",
        "codigo":        codigo,
        "estudiante_id": estudiante_id,
        "turno_dia_id":  turno_dia_id,
        "numero_turno":  numero,
        "tipo_comida":   turno_dia["tipo"],
        "timestamp":     _now(),
    }
    respuesta = JoinQueueResponse(
        numero_turno=numero,
        tipo=turno_dia["tipo"],
        posicion=posicion,
        raciones_restantes=restantes - 1,
        mensaje=f"Eres el número {numero} en la cola de {turno_dia['tipo'].lower()}",
    )
    return respuesta, evento


@router.get("/status", response_model=TurnoStatusResponse)
def queue_status(sid: str):
    session = _require_session(sid)
    codigo  = session["codigo"]

    turno = get_turno_hoy_por_codigo(codigo)
    if not turno:
        raise HTTPException(status_code=404, detail="No tienes turno activo hoy")

    turno_dia_id  = turno["turno_dia_id"]
    raciones_max  = get_raciones_max_turno_dia(turno_dia_id)
    turno_asignado = (
        turno_asignado_de(turno["id"], raciones_max)
        if turno["estado"] == "ATENDIDO" else None
    )
    return TurnoStatusResponse(
        numero_turno=turno["numero_turno"],
        estado=turno["estado"],
        tipo=turno["tipo"],
        posicion=posicion_en_cola(turno_dia_id, turno["numero_turno"]),
        turno_actual=get_turno_actual(turno_dia_id),
        turno_asignado=turno_asignado,
        llamado_at=turno["llamado_at"],
    )


@router.post("/confirm", response_model=ConfirmResponse)
async def confirm_presence(data: ConfirmRequest = Body(...)):
    respuesta, atendido, siguientes = await asyncio.to_thread(_confirmar_presencia, data)
    if atendido:
        await publish("turno.atendido", atendido)  # M5: registrar asistencia
        await _avisar_siguientes(siguientes, atendido["turno_dia_id"], atendido["tipo_comida"])
    return respuesta


def _confirmar_presencia(data: ConfirmRequest) -> tuple[ConfirmResponse, dict | None, list[dict]]:
    session  = _require_session(data.sid)
    codigo   = session["codigo"]

    turno = get_turno_activo_por_codigo(codigo)
    if not turno:
        raise HTTPException(status_code=404, detail="No tienes turno activo")
    if turno["estado"] in ("ATENDIDO", "CANCELADO"):
        raise HTTPException(status_code=400, detail=f"Tu turno está {turno['estado']}")

    turno_dia_id = turno["turno_dia_id"]
    nuevo_estado = confirmar_turno(turno["id"], turno["estado"])

    atendido, siguientes = None, []
    if nuevo_estado == "ATENDIDO":
        atendido = {
            "evento":        "turno.atendido",
            "codigo":        codigo,
            "estudiante_id": get_estudiante_id(codigo),
            "turno_dia_id":  turno_dia_id,
            "numero_turno":  turno["numero_turno"],
            "tipo_comida":   turno["tipo"],
            "timestamp":     _now(),
        }
        siguientes = llamar_siguiente(turno_dia_id)

    raciones_max  = get_raciones_max_turno_dia(turno_dia_id)
    turno_asignado = (
        turno_asignado_de(turno["id"], raciones_max)
        if nuevo_estado == "ATENDIDO" else None
    )
    mensajes = {
        "ATENDIDO":  "Turno confirmado. Dirígete al comedor.",
        "ESPERANDO": "Presencia confirmada. Sigue esperando tu turno.",
    }
    respuesta = ConfirmResponse(
        estado=nuevo_estado,
        mensaje=mensajes[nuevo_estado],
        turno_asignado=turno_asignado,
    )
    return respuesta, atendido, siguientes


async def _avisar_siguientes(siguientes: list[dict], turno_dia_id: int, tipo_comida: str) -> None:
    """
    Llama al siguiente grupo. Se publica al bus en vez de mandar directo al
    manager local: con varios workers de uvicorn, ese estudiante puede estar
    conectado a OTRO proceso (ver ws_bus.py).
    """
    for sig in siguientes:
        await publish_to_session(sig["codigo"], {
            "type":    "llamado",
            "turno":   sig["numero_turno"],
            "mensaje": "¡Es tu turno! Confirma en los próximos 3 minutos.",
        })
        await publish("turno.llamado", {
            "evento":       "turno.llamado",
            "codigo":       sig["codigo"],
            "numero_turno": sig["numero_turno"],
            "tipo_comida":  tipo_comida,
            "push_token":   sig["push_token"],
            "turno_dia_id": turno_dia_id,
            "timestamp":    _now(),
        })


def _salir_de_la_cola(sid: str) -> dict:
    """Parte síncrona de /leave. Corre en el threadpool."""
    codigo = _require_session(sid)["codigo"]

    turno = get_turno_activo_por_codigo(codigo)
    if not turno:
        return {"mensaje": "No había turno activo", "siguientes": [], "turno": None}
    if turno["estado"] in ("ATENDIDO", "CANCELADO"):
        return {"mensaje": "Turno ya finalizado", "siguientes": [], "turno": None}

    cancelar_turno(turno["id"])
    # Si ya lo habían llamado, su cupo pasa de inmediato a la siguiente persona.
    siguientes = llamar_siguiente(turno["turno_dia_id"]) if turno["estado"] == "LLAMADO" else []
    return {"mensaje": "Saliste de la cola", "siguientes": siguientes, "turno": turno}


@router.post("/leave")
async def leave_queue(data: ConfirmRequest = Body(...)):
    r = await run_in_threadpool(_salir_de_la_cola, data.sid)
    for sig in r["siguientes"]:
        await publish_to_session(sig["codigo"], {
            "type":    "llamado",
            "turno":   sig["numero_turno"],
            "mensaje": "¡Es tu turno! Confirma en los próximos 3 minutos.",
        })
        await publish("turno.llamado", {
            "evento":       "turno.llamado",
            "codigo":       sig["codigo"],
            "numero_turno": sig["numero_turno"],
            "tipo_comida":  r["turno"]["tipo"],
            "push_token":   sig["push_token"],
            "turno_dia_id": r["turno"]["turno_dia_id"],
            "timestamp":    _now(),
        })
    return {"status": "ok", "mensaje": r["mensaje"]}


# ── WebSocket ────────────────────────────────────────────────────────────────

@router.websocket("/ws/active-service")
async def active_service_ws(ws: WebSocket):
    """
    Conexión pública (sin sesión) al estado de turnos activos. Al conectar
    recibe el snapshot actual; luego recibe un mensaje nuevo cada vez que el
    servicio activo cambia (lo detecta active_service_worker en worker.py),
    para que la pantalla de inicio se actualice sin que el usuario reingrese.
    """
    await active_service_manager.connect(ws)
    try:
        await ws.send_json(await asyncio.to_thread(active_service_payload))
        while True:
            await ws.receive_text()   # mantiene viva la conexión; el contenido se ignora
    except WebSocketDisconnect:
        active_service_manager.disconnect(ws)
    except Exception:
        active_service_manager.disconnect(ws)


@router.websocket("/ws/{sid}")
async def queue_websocket(ws: WebSocket, sid: str):
    session = get_session(sid)
    if not session:
        await ws.close(code=4001)
        return

    codigo = session["codigo"]
    await manager.connect(codigo, ws)

    try:
        while True:
            msg = await ws.receive_json()

            if msg.get("type") == "ping":
                await asyncio.to_thread(_registrar_ping, codigo)
                await manager.send(codigo, {"type": "pong"})

            elif msg.get("type") == "confirmar":
                confirmado = await asyncio.to_thread(_confirmar_por_ws, codigo)
                if not confirmado:
                    continue
                atendido, siguientes = confirmado
                await publish("turno.atendido", atendido)
                await publish_to_session(codigo, {
                    "type":    "estado",
                    "estado":  "ATENDIDO",
                    "mensaje": "Turno confirmado. Dirígete al comedor.",
                })
                await _avisar_siguientes(siguientes, atendido["turno_dia_id"], atendido["tipo_comida"])

    except WebSocketDisconnect:
        manager.disconnect(codigo)


def _registrar_ping(codigo: str) -> None:
    with db_conn() as conn:
        turno = get_turno_activo_por_codigo(codigo, conn)
        if turno and turno["estado"] in ("ESPERANDO", "LLAMADO"):
            confirmar_turno(turno["id"], "ESPERANDO", conn)


def _confirmar_por_ws(codigo: str) -> tuple[dict, list[dict]] | None:
    with db_conn() as conn:
        turno = get_turno_activo_por_codigo(codigo, conn)
        if not turno or turno["estado"] != "LLAMADO":
            return None
        confirmar_turno(turno["id"], "LLAMADO", conn)
        atendido = {
            "evento":        "turno.atendido",
            "codigo":        codigo,
            "estudiante_id": get_estudiante_id(codigo, conn),
            "turno_dia_id":  turno["turno_dia_id"],
            "numero_turno":  turno["numero_turno"],
            "tipo_comida":   turno["tipo"],
            "timestamp":     _now(),
        }
        return atendido, llamar_siguiente(turno["turno_dia_id"], conn)
