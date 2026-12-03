import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from jose import JWTError, jwt

from app.core.config import get_settings

settings = get_settings()

_BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")
_BCRYPT_ROUNDS = 12


def _sha256_hex(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def is_bcrypt_hash(hashed: str) -> bool:
    """Indica si el hash almacenado ya utiliza bcrypt con sal."""
    return bool(hashed) and hashed.startswith(_BCRYPT_PREFIXES)


def hash_password(password: str) -> str:
    """Hashea la contraseña con bcrypt (sal aleatoria por usuario)."""
    pw_bytes = password.encode("utf-8")[:72]
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Verifica contraseñas almacenadas con bcrypt o SHA-256 heredado."""
    if not hashed:
        return False

    if is_bcrypt_hash(hashed):
        try:
            return bcrypt.checkpw(plain.encode("utf-8")[:72], hashed.encode("utf-8"))
        except (ValueError, TypeError):
            return False

    return hmac.compare_digest(_sha256_hex(plain).lower(), hashed.lower())


def create_access_token(payload: dict[str, Any]) -> str:
    """Genera un JWT firmado con los claims de sesión."""
    data = payload.copy()
    expire = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expire_hours)
    data.update({"exp": expire})
    return jwt.encode(data, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any] | None:
    """Decodifica y valida un JWT. Retorna None si es inválido o expiró."""
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None
