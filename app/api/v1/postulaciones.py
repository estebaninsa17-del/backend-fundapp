from typing import Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.core.dependencies import AdminUser, CurrentUser, get_user_id, is_admin_payload
from app.domain.schemas.voluntario import (
    CreatePostulacionDTO,
    PostulacionResponse,
    UpdateEstadoPostulacionDTO,
)
from app.infrastructure.repositories.actividad_repository import ActividadRepository
from app.infrastructure.repositories.voluntario_repository import VoluntarioRepository
from app.infrastructure.supabase_client import get_supabase_admin
from app.services.voluntario_service import VoluntarioService

router = APIRouter(prefix="/postulaciones", tags=["Postulaciones"])


def _service() -> VoluntarioService:
    db = get_supabase_admin()
    return VoluntarioService(VoluntarioRepository(db), ActividadRepository(db))


@router.get(
    "/",
    response_model=list[PostulacionResponse],
    summary="Listar postulaciones (Admin: todas | Voluntario: las suyas)",
)
def list_postulaciones(
    current_user: CurrentUser,
    usuario_id: Optional[int] = Query(None, description="Filtrar por ID de usuario (solo Admin)"),
):
    svc = _service()
    if is_admin_payload(current_user):
        return svc.get_postulaciones(usuario_id)
    return svc.get_postulaciones(get_user_id(current_user))


@router.get(
    "/usuario/{idusuarios}",
    response_model=list[PostulacionResponse],
    summary="Consultar postulaciones de un usuario",
)
def list_postulaciones_by_usuario(idusuarios: int, current_user: CurrentUser):
    if not is_admin_payload(current_user) and get_user_id(current_user) != idusuarios:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo puedes consultar tus propias postulaciones",
        )
    return _service().get_postulaciones(idusuarios)


@router.post(
    "/",
    response_model=PostulacionResponse,
    status_code=201,
    summary="Postularse a una actividad",
)
def create_postulacion(dto: CreatePostulacionDTO, current_user: CurrentUser):
    return _service().postular(get_user_id(current_user), dto)


@router.patch(
    "/{idpostulaciones}/estado",
    response_model=PostulacionResponse,
    summary="Actualizar estado de una postulación [Admin]",
)
def update_estado_postulacion(
    idpostulaciones: int,
    dto: UpdateEstadoPostulacionDTO,
    admin: AdminUser,
):
    return _service().update_estado(idpostulaciones, dto.estado)
