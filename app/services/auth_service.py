from fastapi import HTTPException, status
from postgrest.exceptions import APIError

from app.core.security import create_access_token, hash_password, is_bcrypt_hash, verify_password
from app.domain.schemas.auth import (
    LoginDTO,
    RegisterDTO,
    UpdateProfileDTO,
    UserProfileResponse,
)
from app.infrastructure.repositories.asistencia_repository import AsistenciaRepository
from app.infrastructure.repositories.certificado_repository import CertificadoRepository
from app.infrastructure.repositories.donacion_repository import DonacionRepository
from app.infrastructure.repositories.usuario_repository import UsuarioRepository


def _is_duplicate_document_error(exc: Exception) -> bool:
    error_text = str(exc).lower()
    return (
        "usuarios_numerodocumento_key" in error_text
        or ("duplicate key" in error_text and "documento" in error_text)
        or ("unique constraint" in error_text and "documento" in error_text)
    )


def _is_duplicate_email_error(exc: Exception) -> bool:
    error_text = str(exc).lower()
    return (
        "usuarios_correo_key" in error_text
        or ("duplicate key" in error_text and ("correo" in error_text or "email" in error_text))
        or ("unique constraint" in error_text and ("correo" in error_text or "email" in error_text))
    )


def _split_full_name(nombrecompleto: str) -> tuple[str, str]:
    parts = [p for p in (nombrecompleto or "").strip().split(" ") if p]
    if not parts:
        return "Voluntario", ""
    return parts[0], " ".join(parts[1:])


class AuthService:
    def __init__(
        self,
        repo: UsuarioRepository,
        donacion_repo: DonacionRepository | None = None,
        certificado_repo: CertificadoRepository | None = None,
        asistencia_repo: AsistenciaRepository | None = None,
    ):
        self._repo = repo
        self._donaciones = donacion_repo
        self._certificados = certificado_repo
        self._asistencias = asistencia_repo

    def _compute_stats(self, idusuarios: int) -> tuple[int, int, float]:
        horas = 0
        certs = 0
        donaciones = 0.0

        if self._donaciones:
            try:
                confirmed = self._donaciones.find_confirmed_by_usuario(idusuarios)
                donaciones = sum(float(d.get("monto") or 0) for d in confirmed)
            except Exception:
                pass

        if self._certificados:
            try:
                certs = len(self._certificados.find_by_usuario(idusuarios))
            except Exception:
                pass

        if self._asistencias:
            try:
                asistencias = self._asistencias.find_all(idusuarios=idusuarios)
                horas = len(asistencias) * 4
            except Exception:
                pass

        return horas, certs, donaciones

    def _build_user_profile(self, usuario: dict, rol: str) -> UserProfileResponse:
        idusuarios = int(usuario["idusuarios"])
        nombrecompleto = str(usuario.get("nombrecompleto") or "Voluntario")
        nombres, apellidos = _split_full_name(nombrecompleto)
        horas, certs, donaciones = self._compute_stats(idusuarios)

        fecharegisto = usuario.get("fecharegisto")
        return UserProfileResponse(
            idusuarios=idusuarios,
            nombrecompleto=nombrecompleto,
            nombres=nombres,
            apellidos=apellidos,
            numerodocumento=usuario.get("numerodocumento"),
            tipodocumento=usuario.get("tipodocumento"),
            correo=str(usuario.get("correo") or ""),
            telefono=usuario.get("telefono"),
            direccion=usuario.get("direccion"),
            ciudad=usuario.get("ciudad"),
            estadodecuenta=usuario.get("estadodecuenta"),
            fecharegisto=str(fecharegisto) if fecharegisto is not None else None,
            rol=rol,
            esAdmin=(rol == "admin"),
            horas_acumuladas=horas,
            total_certificados=certs,
            total_donaciones=donaciones,
        )

    def _build_token(self, idusuarios: int, rol: str) -> str:
        is_admin = rol == "admin"
        return create_access_token(
            {
                "sub": str(idusuarios),
                "id": idusuarios,
                "idusuarios": idusuarios,
                "rol": rol,
                "esAdmin": is_admin,
                "es_admin": is_admin,
            }
        )

    def login(self, dto: LoginDTO) -> dict:
        """Autentica al usuario verificando contraseña y estado activo de la cuenta."""
        email_clean = str(dto.email).strip().lower()
        usuario = self._repo.find_by_email(email_clean)
        if not usuario:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Credenciales inválidas",
            )

        stored_hash = usuario.get("contrasena", "")
        if not verify_password(dto.password, stored_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Credenciales inválidas",
            )

        if (usuario.get("estadodecuenta") or "").strip().lower() != "activo":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cuenta inactiva. Contacta al administrador.",
            )

        if not is_bcrypt_hash(stored_hash):
            self._repo.update(usuario["idusuarios"], {"contrasena": hash_password(dto.password)})

        rol = self._repo.get_role(usuario["idusuarios"])
        user_profile = self._build_user_profile(usuario, rol)
        token = self._build_token(user_profile.idusuarios, rol)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user_profile,
        }

    def register(self, dto: RegisterDTO) -> dict:
        email_clean = str(dto.email).strip().lower()
        if self._repo.find_by_email(email_clean):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Este correo electrónico ya está registrado.",
            )

        if self._repo.find_by_numero_documento(int(dto.numerodocumento)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Este número de documento ya está registrado.",
            )

        payload = {
            "nombrecompleto": dto.nombrecompleto.strip(),
            "numerodocumento": int(dto.numerodocumento),
            "tipodocumento": dto.tipodocumento,
            "correo": email_clean,
            "contrasena": hash_password(dto.password),
            "estadodecuenta": "Activo",
        }
        if dto.telefono is not None:
            payload["telefono"] = dto.telefono
        if dto.direccion is not None:
            payload["direccion"] = dto.direccion
        if dto.ciudad is not None:
            payload["ciudad"] = dto.ciudad

        try:
            new_user = self._repo.create(payload)
        except APIError as exc:
            if _is_duplicate_document_error(exc):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Este número de documento ya está registrado.",
                ) from exc
            if _is_duplicate_email_error(exc):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Este correo electrónico ya está registrado.",
                ) from exc
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se pudo registrar el usuario. Revisa los datos e inténtalo nuevamente.",
            ) from exc

        if not new_user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="No se pudo registrar el usuario. Revisa los datos e inténtalo nuevamente.",
            )

        user_profile = self._build_user_profile(new_user, "voluntario")
        token = self._build_token(user_profile.idusuarios, "voluntario")
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user_profile,
        }

    def get_me(self, idusuarios: int) -> UserProfileResponse:
        usuario = self._repo.find_by_id(idusuarios)
        if not usuario:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuario no encontrado",
            )
        rol = self._repo.get_role(idusuarios)
        return self._build_user_profile(usuario, rol)

    def update_me(self, idusuarios: int, dto: UpdateProfileDTO) -> UserProfileResponse:
        existing = self._repo.find_by_id(idusuarios)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuario no encontrado",
            )
        changes = dto.model_dump(exclude_none=True)
        if not changes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Sin datos para actualizar",
            )
        updated = self._repo.update(idusuarios, changes)
        rol = self._repo.get_role(idusuarios)
        return self._build_user_profile(updated or {**existing, **changes}, rol)
