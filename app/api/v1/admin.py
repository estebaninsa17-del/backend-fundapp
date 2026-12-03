from fastapi import APIRouter

from app.core.dependencies import AdminUser
from app.domain.schemas.asistencia import AsistenciaResponse
from app.domain.schemas.voluntario import PostulacionResponse
from app.infrastructure.repositories.asistencia_repository import AsistenciaRepository
from app.infrastructure.repositories.donacion_repository import DonacionRepository
from app.infrastructure.repositories.voluntario_repository import VoluntarioRepository
from app.infrastructure.supabase_client import get_supabase_admin

router = APIRouter(prefix="/admin", tags=["Administración"])


@router.get("/stats", summary="Estadísticas generales del sistema [Admin]")
def get_stats(admin: AdminUser):
    db = get_supabase_admin()
    donacion_stats = DonacionRepository(db).get_stats()
    vol_repo = VoluntarioRepository(db)

    usuarios_res = (
        db.schema("usuarios").from_("usuarios")
        .select("idusuarios")
        .execute()
    )
    actividades_res = (
        db.schema("voluntariado").from_("actividades")
        .select("idactividades")
        .execute()
    )

    try:
        asistencias_res = (
            db.schema("public").from_("asistencias")
            .select("id")
            .execute()
        )
        asistencias_total = len(asistencias_res.data or [])
    except Exception:
        asistencias_total = 0

    return {
        "usuarios_total": len(usuarios_res.data or []),
        "actividades_total": len(actividades_res.data or []),
        "voluntarios_total": vol_repo.count_all(),
        "postulaciones_total": vol_repo.count_all_postulaciones(),
        "asistencias_total": asistencias_total,
        **donacion_stats,
    }


@router.get(
    "/asistencias",
    response_model=list[AsistenciaResponse],
    summary="Listado global de asistencias GPS [Admin]",
)
def get_all_admin_asistencias(admin: AdminUser):
    return AsistenciaRepository(get_supabase_admin()).find_all()


@router.get(
    "/postulaciones",
    response_model=list[PostulacionResponse],
    summary="Listado global de postulaciones [Admin]",
)
def get_all_admin_postulaciones(admin: AdminUser):
    return VoluntarioRepository(get_supabase_admin()).find_all_postulaciones()
