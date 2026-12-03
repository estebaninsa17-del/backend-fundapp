from fastapi import APIRouter

from app.core.dependencies import CurrentUser, get_user_id
from app.domain.schemas.auth import (
    LoginDTO,
    RegisterDTO,
    TokenResponse,
    UpdateProfileDTO,
    UserProfileResponse,
)
from app.infrastructure.repositories.asistencia_repository import AsistenciaRepository
from app.infrastructure.repositories.certificado_repository import CertificadoRepository
from app.infrastructure.repositories.donacion_repository import DonacionRepository
from app.infrastructure.repositories.usuario_repository import UsuarioRepository
from app.infrastructure.supabase_client import get_supabase_admin
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Autenticación"])


def _service() -> AuthService:
    db = get_supabase_admin()
    return AuthService(
        repo=UsuarioRepository(db),
        donacion_repo=DonacionRepository(db),
        certificado_repo=CertificadoRepository(db),
        asistencia_repo=AsistenciaRepository(db),
    )


@router.post("/login", response_model=TokenResponse, summary="Iniciar sesión (Web y Móvil)")
def login(dto: LoginDTO):
    """Autentica usuarios existentes (SHA-256 o bcrypt) y retorna JWT + perfil con métricas reales."""
    return _service().login(dto)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=201,
    summary="Registrar nuevo usuario",
)
def register(dto: RegisterDTO):
    """Crea una cuenta compartida para Web y Móvil en usuarios.usuarios."""
    return _service().register(dto)


@router.get("/me", response_model=UserProfileResponse, summary="Obtener perfil y métricas del usuario actual")
def me(current_user: CurrentUser):
    """Retorna el perfil actualizado desde Supabase junto con horas, certificados y donaciones."""
    return _service().get_me(get_user_id(current_user))


@router.patch("/me", response_model=UserProfileResponse, summary="Actualizar perfil del usuario actual")
def update_me(dto: UpdateProfileDTO, current_user: CurrentUser):
    """Permite actualizar nombre, teléfono, dirección o ciudad del usuario autenticado."""
    return _service().update_me(get_user_id(current_user), dto)
