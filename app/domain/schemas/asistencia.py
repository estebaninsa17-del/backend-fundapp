from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, field_validator


class CheckInDTO(BaseModel):
    actividades_idactividades: int
    postulaciones_idpostulaciones: Optional[int] = None
    usuarios_idusuarios: Optional[int] = None
    lat_registrada: float
    lng_registrada: float
    precision_gps: str = "Alta"


class CheckOutDTO(BaseModel):
    pasos_sesion: int = 0
    distancia_km: float = 0.0
    calorias: int = 0
    foto_evidencia_url: Optional[str] = None

    @field_validator("pasos_sesion", "calorias")
    @classmethod
    def non_negative_int(cls, value: int) -> int:
        if value < 0:
            raise ValueError("El valor no puede ser negativo")
        return value

    @field_validator("distancia_km")
    @classmethod
    def non_negative_float(cls, value: float) -> float:
        if value < 0:
            raise ValueError("La distancia no puede ser negativa")
        return value


class AsistenciaResponse(BaseModel):
    id: str
    usuarios_idusuarios: int
    actividades_idactividades: int
    postulaciones_idpostulaciones: Optional[int] = None
    lat_registrada: float
    lng_registrada: float
    distancia_metros: int
    precision_gps: str
    check_in_at: datetime
    check_out_at: Optional[datetime] = None
    pasos_sesion: int = 0
    distancia_km: float = 0.0
    calorias: int = 0
    foto_evidencia_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
