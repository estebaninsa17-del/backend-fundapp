from fastapi import HTTPException, status

from app.domain.schemas.voluntario import CreatePostulacionDTO
from app.infrastructure.repositories.actividad_repository import ActividadRepository
from app.infrastructure.repositories.voluntario_repository import VoluntarioRepository

_ESTADO_CANONICAL = {
    "pendiente": "Pendiente",
    "aprobado": "Aprobado",
    "aprobada": "Aprobado",
    "rechazado": "Rechazado",
    "rechazada": "Rechazado",
    "completado": "Completado",
    "completada": "Completado",
    "cancelada": "Cancelada",
    "cancelado": "Cancelada",
}


class VoluntarioService:
    def __init__(
        self,
        repo: VoluntarioRepository,
        actividad_repo: ActividadRepository | None = None,
    ):
        self._repo = repo
        self._actividades = actividad_repo

    def get_postulaciones(self, idusuarios: int | None) -> list[dict]:
        if idusuarios is None:
            return self._repo.find_all_postulaciones()
        return self._repo.find_postulaciones_by_usuario(idusuarios)

    def postular(self, idusuarios: int, dto: CreatePostulacionDTO) -> dict:
        if self._actividades and not self._actividades.find_by_id(dto.actividades_idactividades):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Actividad no encontrada",
            )

        voluntario = self._repo.get_or_create_voluntario(idusuarios)

        existing = self._repo.find_postulacion_existente(
            voluntario["idvoluntarios"], dto.actividades_idactividades
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya estás postulado a esta actividad",
            )

        return self._repo.create_postulacion(
            {
                "voluntarios_idvoluntarios": voluntario["idvoluntarios"],
                "voluntarios_usuarios_idusuarios": idusuarios,
                "usuarios_idusuarios": idusuarios,
                "actividades_idactividades": dto.actividades_idactividades,
                "estadopostulacion": "Pendiente",
                "comentario": dto.comentario,
            }
        )

    def update_estado(self, idpostulaciones: int, estadopostulacion: str) -> dict:
        canonical = _ESTADO_CANONICAL.get(estadopostulacion.strip().lower())
        if not canonical:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Estado inválido. Valores permitidos: Pendiente, Aprobado, Rechazado, Completado, Cancelada",
            )
        postulacion = self._repo.update_estado(idpostulaciones, canonical)
        if not postulacion:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Postulación no encontrada",
            )
        return postulacion

    def get_all_voluntarios(self) -> list[dict]:
        return self._repo.list_all()
