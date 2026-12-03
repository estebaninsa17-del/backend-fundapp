from fastapi import APIRouter

from app.core.dependencies import AdminUser, CurrentUser, get_user_id, is_admin_payload
from app.domain.schemas.voluntario import CreatePostulacionDTO, UpdateEstadoDTO
from app.infrastructure.repositories.actividad_repository import ActividadRepository
from app.infrastructure.repositories.voluntario_repository import VoluntarioRepository
from app.infrastructure.supabase_client import get_supabase_admin
from app.services.voluntario_service import VoluntarioService

router = APIRouter(prefix="/voluntarios", tags=["Voluntarios"])


def _service() -> VoluntarioService:
    db = get_supabase_admin()
    return VoluntarioService(VoluntarioRepository(db), ActividadRepository(db))


@router.get("/", summary="Listar todos los voluntarios [Admin]")
def list_voluntarios(admin: AdminUser):
    return _service().get_all_voluntarios()


# Compatibilidad silenciosa con rutas legacy del frontend web (ocultas en OpenAPI para evitar duplicados)
@router.get("/postulaciones", include_in_schema=False)
def legacy_list_postulaciones(current_user: CurrentUser):
    svc = _service()
    if is_admin_payload(current_user):
        return svc.get_postulaciones(None)
    return svc.get_postulaciones(get_user_id(current_user))


@router.post("/postulaciones", status_code=201, include_in_schema=False)
def legacy_postular(dto: CreatePostulacionDTO, current_user: CurrentUser):
    return _service().postular(get_user_id(current_user), dto)


@router.patch("/postulaciones", include_in_schema=False)
def legacy_update_estado(dto: UpdateEstadoDTO, admin: AdminUser):
    return _service().update_estado(dto.id, dto.estado)
