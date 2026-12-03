from typing import Optional
from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUser
from app.domain.schemas.asistencia import AsistenciaResponse, CheckInDTO, CheckOutDTO
from app.infrastructure.repositories.actividad_repository import ActividadRepository
from app.infrastructure.repositories.asistencia_repository import AsistenciaRepository
from app.infrastructure.supabase_client import get_supabase_admin
from app.services.asistencia_service import AsistenciaService

router = APIRouter(prefix="/asistencias", tags=["Asistencias GPS"])


def _service() -> AsistenciaService:
    db = get_supabase_admin()
    return AsistenciaService(AsistenciaRepository(db), ActividadRepository(db))


@router.get(
    "/",
    response_model=list[AsistenciaResponse],
    summary="Listar asistencias GPS (Admin: todas | Voluntario: las suyas)",
)
def list_asistencias(
    current_user: CurrentUser,
    usuario_id: Optional[int] = Query(None, description="Filtrar por usuario (solo Admin)"),
):
    return _service().list_asistencias(current_user, usuario_id)


@router.post(
    "/",
    response_model=AsistenciaResponse,
    status_code=201,
    summary="Registrar check-in GPS con validación Haversine (Móvil)",
)
def check_in(dto: CheckInDTO, current_user: CurrentUser):
    return _service().check_in(current_user, dto)


@router.patch(
    "/{asistencia_id}",
    response_model=AsistenciaResponse,
    summary="Registrar check-out con métricas de podómetro y evidencia (Móvil)",
)
def check_out(asistencia_id: str, dto: CheckOutDTO, current_user: CurrentUser):
    return _service().check_out(asistencia_id, current_user, dto)
