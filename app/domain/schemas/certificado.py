from typing import Optional
from pydantic import BaseModel, ConfigDict


class CreateCertificadoDTO(BaseModel):
    usuarios_idusuarios: int
    actividades_idactividades: int
    nombrevoluntario: Optional[str] = None
    actividadasociada: Optional[str] = None


class CertificadoResponse(BaseModel):
    idcertificados: int
    nombrevoluntario: str
    actividadasociada: str
    voluntarios_idvoluntarios: Optional[int] = None
    voluntarios_usuarios_idusuarios: Optional[int] = None
    actividades_idactividades: Optional[int] = None
    usuarios_idusuarios: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class ValidarCertificadoDTO(BaseModel):
    numerodocumento: int
    tipodocumento: str
