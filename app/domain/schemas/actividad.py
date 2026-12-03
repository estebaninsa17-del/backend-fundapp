from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, model_validator


def _normalize_actividad_aliases(data: Any) -> Any:
    if not isinstance(data, dict):
        return data
    normalized = dict(data)
    if "nombreactividad" not in normalized and "titulo" in normalized:
        normalized["nombreactividad"] = normalized.pop("titulo")
    if "fechainicio" not in normalized and "fecha" in normalized:
        normalized["fechainicio"] = normalized.pop("fecha")
    if "cuposdisponibles" not in normalized and "cupos_totales" in normalized:
        normalized["cuposdisponibles"] = normalized.pop("cupos_totales")
    return normalized


class ActividadBase(BaseModel):
    nombreactividad: str
    descripcion: Optional[str] = None
    fechainicio: str
    fechafin: Optional[str] = None
    ubicaciones_idubicaciones: Optional[int] = None
    cuposdisponibles: Optional[int] = None
    latitud: Optional[float] = None
    longitud: Optional[float] = None
    radio_permitido_metros: Optional[int] = None
    categoria: Optional[str] = None
    imagen_url: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def apply_aliases(cls, value: Any) -> Any:
        return _normalize_actividad_aliases(value)


class CreateActividadDTO(ActividadBase):
    pass


class UpdateActividadDTO(BaseModel):
    nombreactividad: Optional[str] = None
    descripcion: Optional[str] = None
    fechainicio: Optional[str] = None
    fechafin: Optional[str] = None
    ubicaciones_idubicaciones: Optional[int] = None
    cuposdisponibles: Optional[int] = None
    latitud: Optional[float] = None
    longitud: Optional[float] = None
    radio_permitido_metros: Optional[int] = None
    categoria: Optional[str] = None
    imagen_url: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def apply_aliases(cls, value: Any) -> Any:
        return _normalize_actividad_aliases(value)


class ActividadResponse(BaseModel):
    idactividades: int
    nombreactividad: str
    descripcion: Optional[str] = None
    fechainicio: Optional[str] = None
    fechafin: Optional[str] = None
    ubicaciones_idubicaciones: Optional[int] = None
    cuposdisponibles: Optional[int | str] = None
    nombreubicacion: Optional[str] = None
    direccionubicacion: Optional[str] = None
    latitud: Optional[float] = None
    longitud: Optional[float] = None
    radio_permitido_metros: Optional[int] = 100
    categoria: Optional[str] = None
    imagen_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
