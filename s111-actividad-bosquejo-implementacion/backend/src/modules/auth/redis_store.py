import json
import os

import redis

SESSION_TTL = 8 * 3600  # 8 horas

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            decode_responses=True,
        )
    return _client


def create_session(sid: str, codigo: str, email: str, nombre: str, creditos: int, foto_base64: str = "") -> None:
    """
    Crea una sesión para el estudiante.
    Si el usuario ya tiene una sesión activa, la invalida primero (single-session).
    La foto se guarda en sesión (no en DB) para que siempre refleje la foto vigente en ORCE.
    """
    r = get_redis()

    old_sid = r.get(f"user_session:{codigo}")
    if old_sid and old_sid != sid:
        r.delete(f"session:{old_sid}")

    payload = json.dumps({"codigo": codigo, "email": email, "nombre": nombre, "creditos": creditos, "foto_base64": foto_base64})
    r.setex(f"session:{sid}", SESSION_TTL, payload)
    r.setex(f"user_session:{codigo}", SESSION_TTL, sid)


def get_session(sid: str) -> dict | None:
    raw = get_redis().get(f"session:{sid}")
    return json.loads(raw) if raw else None


def delete_session(sid: str) -> None:
    r = get_redis()
    raw = r.get(f"session:{sid}")
    if raw:
        codigo = json.loads(raw).get("codigo")
        if codigo:
            r.delete(f"user_session:{codigo}")
    r.delete(f"session:{sid}")
