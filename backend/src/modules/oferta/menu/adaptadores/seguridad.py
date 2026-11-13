import hashlib
import math
import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis import Redis


bearer = HTTPBearer(auto_error=False, scheme_name="BearerAuth", bearerFormat="JWT")


def validar_credencial(
    credencial: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    def error(code, detail):
        return HTTPException(401, detail={"code": code, "detail": detail},
                             headers={"WWW-Authenticate": "Bearer"})
    if credencial is None:
        raise error("no_autorizado", "Falta la credencial o no es válida")
    key = os.getenv("MENU_JWT_KEY")
    if not key:
        raise RuntimeError("Configure MENU_JWT_KEY con la clave del sistema de turnos")
    try:
        jwt.decode(credencial.credentials, key,
                   algorithms=[os.getenv("MENU_JWT_ALGORITHM", "HS256")],
                   options={"require": ["exp"], "verify_aud": False})
    except jwt.ExpiredSignatureError:
        raise error("token_expirado", "El token venció, solicite uno nuevo")
    except jwt.InvalidTokenError:
        raise error("no_autorizado", "Falta la credencial o no es válida")
    return hashlib.sha256(credencial.credentials.encode()).hexdigest()


class LimiteRedis:
    SCRIPT = """
    local count = redis.call('INCR', KEYS[1])
    if count == 1 then redis.call('PEXPIRE', KEYS[1], 60000) end
    return {count, redis.call('PTTL', KEYS[1])}
    """

    def verificar(self, credencial):
        redis = Redis(host=os.getenv("REDIS_HOST", "localhost"),
                      port=int(os.getenv("REDIS_PORT", "6379")),
                      password=os.getenv("REDIS_PASSWORD") or None,
                      db=int(os.getenv("REDIS_DB", "0")))
        try:
            count, ttl = redis.eval(self.SCRIPT, 1, "menu:limite:" + credencial)
        finally:
            redis.close()
        if count > 60:
            segundos = max(1, math.ceil(ttl / 1000))
            raise HTTPException(429, detail={"code": "limite_excedido",
                "detail": f"Demasiadas llamadas, intente de nuevo en {segundos} segundos"},
                headers={"Retry-After": str(segundos)})
