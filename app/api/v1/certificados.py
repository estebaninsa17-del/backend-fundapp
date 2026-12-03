from typing import Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.core.dependencies import AdminUser, CurrentUser, get_user_id, is_admin_payload
from app.domain.schemas.certificado import (
    CertificadoResponse,
    CreateCertificadoDTO,
    ValidarCertificadoDTO,
)
from app.infrastructure.repositories.actividad_repository import ActividadRepository
from app.infrastructure.repositories.certificado_repository import CertificadoRepository
from app.infrastructure.repositories.donacion_repository import DonacionRepository
from app.infrastructure.repositories.usuario_repository import UsuarioRepository
from app.infrastructure.repositories.voluntario_repository import VoluntarioRepository
from app.infrastructure.supabase_client import get_supabase_admin
from app.services.certificado_service import CertificadoService

router = APIRouter(prefix="/certificados", tags=["Certificados"])


def _service() -> CertificadoService:
    db = get_supabase_admin()
    return CertificadoService(
        cert_repo=CertificadoRepository(db),
        donacion_repo=DonacionRepository(db),
        usuario_repo=UsuarioRepository(db),
        voluntario_repo=VoluntarioRepository(db),
        actividad_repo=ActividadRepository(db),
    )


@router.get(
    "/",
    response_model=list[CertificadoResponse],
    summary="Listar certificados de voluntariado (Admin: todos | Voluntario: los suyos)",
)
def list_certificados(
    current_user: CurrentUser,
    usuario_id: Optional[int] = Query(None, description="Filtrar por usuario (solo Admin)"),
):
    svc = _service()
    if is_admin_payload(current_user):
        return svc.get_certificados_voluntario(usuario_id) if usuario_id is not None else svc.get_all()
    return svc.get_certificados_voluntario(get_user_id(current_user))


@router.get("/voluntariado", summary="Mis certificados de voluntariado")
def mis_certificados_voluntariado(current_user: CurrentUser):
    return _service().get_certificados_voluntario(get_user_id(current_user))


@router.get("/donaciones", summary="Mis certificados de donaciones")
def mis_certificados_donacion(current_user: CurrentUser):
    return _service().get_certificados_donacion(get_user_id(current_user))


@router.get(
    "/usuario/{idusuarios}",
    response_model=list[CertificadoResponse],
    summary="Consultar certificados de voluntariado por usuario",
)
def certificados_por_usuario(idusuarios: int, current_user: CurrentUser):
    if not is_admin_payload(current_user) and get_user_id(current_user) != idusuarios:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo puedes consultar tus propios certificados",
        )
    return _service().get_certificados_voluntario(idusuarios)


@router.post(
    "/",
    response_model=CertificadoResponse,
    status_code=201,
    summary="Emitir certificado de voluntariado [Admin]",
)
def emitir_certificado(dto: CreateCertificadoDTO, admin: AdminUser):
    return _service().create(dto)


@router.post("/validar", summary="Validar certificados por documento (público)")
def validar_certificados(dto: ValidarCertificadoDTO):
    return _service().validar_por_documento(dto.numerodocumento, dto.tipodocumento)
