from typing import Optional
from pydantic import BaseModel, ConfigDict


class CreatePostulacionDTO(BaseModel):
    actividades_idactividades: int
    comentario: Optional[str] = None


class UpdateEstadoPostulacionDTO(BaseModel):
    estado: str


class UpdateEstadoDTO(BaseModel):
    id: int
    estado: str


class PostulacionResponse(BaseModel):
    idpostulaciones: int
    fechapostulacion: Optional[str] = None
    estadopostulacion: str
    voluntarios_idvoluntarios: int
    usuarios_idusuarios: Optional[int] = None
    actividades_idactividades: int
    comentario: Optional[str] = None
    diasespera: Optional[int] = None
    voluntario: Optional[str] = None
    nombreactividad: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
