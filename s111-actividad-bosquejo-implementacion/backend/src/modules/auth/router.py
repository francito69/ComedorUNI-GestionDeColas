import uuid

from fastapi import APIRouter, Body, HTTPException

from .biometric import compare_faces
from .estudiante_repo import upsert_estudiante
from .redis_store import create_session, delete_session, get_session
from .schemas import (
    BiometricVerifyRequest,
    BiometricVerifyResponse,
    LogoutRequest,
    ParseDataRequest,
    ParseDataResponse,
)
from .service import parse_student_data

router = APIRouter()


@router.post("/parse-data", response_model=ParseDataResponse)
def parse_data(data: ParseDataRequest = Body(...)):
    result = parse_student_data(data.home_html, data.cursos_html, data.datos_html)

    # Persiste en DB (no crítico — si falla, la sesión Redis sigue funcionando)
    try:
        upsert_estudiante(
            codigo=result["codigo"],
            nombres=result["nombres"],
            apellido_paterno=result["apellido_paterno"],
            apellido_materno=result["apellido_materno"],
            email=result["email"],
        )
        print(f"[*] Estudiante guardado en DB: {result['codigo']}")
    except Exception as e:
        import traceback
        print(f"[!] Error al guardar en DB:")
        traceback.print_exc()

    sid = str(uuid.uuid4())
    create_session(
        sid=sid,
        codigo=result["codigo"],
        email=result["email"],
        nombre=result["nombre"],
        creditos=result["creditos_llevados"],
        foto_base64=result["foto_base64"],   # foto vigente de ORCE, no se persiste en DB
    )

    return ParseDataResponse(
        sid=sid,
        nombre=result["nombre"],
        codigo=result["codigo"],
        email=result["email"],
        creditos_llevados=result["creditos_llevados"],
    )


@router.post("/verify-biometric", response_model=BiometricVerifyResponse)
def verify_biometric(data: BiometricVerifyRequest = Body(...)):
    session = get_session(data.sid)
    if not session:
        raise HTTPException(status_code=401, detail="Sesión inválida o expirada")

    foto_ref = session.get("foto_base64")
    if not foto_ref:
        raise HTTPException(status_code=404, detail="No hay foto de referencia en sesión")

    try:
        verified, distance = compare_faces(foto_ref, data.photo_base64)
    except Exception as e:
        print(f"[!] Error en comparación biométrica: {e}")
        raise HTTPException(status_code=500, detail="Error al procesar la comparación de rostros")

    return BiometricVerifyResponse(
        verified=verified,
        distance=distance,
        message="Identidad verificada correctamente" if verified else "La foto no coincide con el registro",
    )


@router.get("/me")
def get_me(sid: str):
    """Valida el sid y devuelve los datos de sesión. Usado al reabrir la app."""
    session = get_session(sid)
    if not session:
        raise HTTPException(status_code=401, detail="Sesión expirada")
    return {
        "sid":               sid,
        "codigo":            session["codigo"],
        "nombre":            session["nombre"],
        "email":             session["email"],
        "creditos_llevados": session["creditos"],
    }


@router.post("/logout")
def logout(data: LogoutRequest = Body(...)):
    if not get_session(data.sid):
        raise HTTPException(status_code=400, detail="Sesión no encontrada o ya expirada")
    delete_session(data.sid)
    return {"status": "success", "message": "Sesión cerrada correctamente"}
