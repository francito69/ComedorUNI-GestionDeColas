from pydantic import BaseModel


class ParseDataRequest(BaseModel):
    home_html: str = ""
    cursos_html: str = ""
    datos_html: str = ""


class ParseDataResponse(BaseModel):
    sid: str
    nombre: str
    codigo: str
    email: str
    creditos_llevados: int


class BiometricVerifyRequest(BaseModel):
    sid: str
    photo_base64: str


class BiometricVerifyResponse(BaseModel):
    verified: bool
    distance: float
    message: str


class LogoutRequest(BaseModel):
    sid: str
