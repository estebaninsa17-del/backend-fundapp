from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_token

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    description="Token JWT obtenido en POST /api/v1/auth/login (formato: Bearer <token>)",
)


def is_admin_payload(user: dict) -> bool:
    if user.get("esAdmin") is True or user.get("es_admin") is True:
        return True
    rol = str(user.get("rol") or user.get("role") or "").strip().lower()
    return rol in {"admin", "administrador", "administrador general"}


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
) -> dict:
    """Extrae y valida el JWT. Lanza 401 si es inválido o falta."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token requerido",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def get_current_admin(
    current_user: Annotated[dict, Depends(get_current_user)]
) -> dict:
    """Valida que el usuario autenticado tenga rol de administrador."""
    if not is_admin_payload(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere rol de administrador",
        )
    return current_user


def get_optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
) -> dict | None:
    """Extrae el usuario si hay token, pero permite acceso anónimo si no se envía."""
    if not credentials or not credentials.credentials:
        return None
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def get_user_id(user: dict) -> int:
    """Extrae el ID entero del usuario desde el payload del JWT."""
    raw_id = user.get("idusuarios", user.get("id", user.get("sub")))
    if raw_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sin identificador de usuario",
        )
    try:
        return int(raw_id)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identificador de usuario inválido en el token",
        ) from exc


CurrentUser = Annotated[dict, Depends(get_current_user)]
AdminUser = Annotated[dict, Depends(get_current_admin)]
OptionalUser = Annotated[dict | None, Depends(get_optional_user)]
