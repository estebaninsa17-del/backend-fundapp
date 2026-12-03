from typing import Optional
from pydantic import BaseModel, EmailStr, field_validator


class LoginDTO(BaseModel):
    email: EmailStr
    password: str


class RegisterDTO(BaseModel):
    nombrecompleto: str
    numerodocumento: str
    tipodocumento: str = "CC"
    email: EmailStr
    password: str
    telefono: Optional[int] = None
    direccion: Optional[str] = None
    ciudad: Optional[str] = None

    @field_validator("numerodocumento")
    @classmethod
    def documento_numerico(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("El numero de documento debe contener solo digitos")
        return value

    @field_validator("password")
    @classmethod
    def password_segura(cls, value: str) -> str:
        """Exige una longitud mínima de 8 caracteres para contraseñas nuevas."""
        if len(value.strip()) < 8:
            raise ValueError("La contraseña debe tener al menos 8 caracteres")
        return value


class UpdateProfileDTO(BaseModel):
    nombrecompleto: Optional[str] = None
    telefono: Optional[int] = None
    direccion: Optional[str] = None
    ciudad: Optional[str] = None


class UserProfileResponse(BaseModel):
    idusuarios: int
    nombrecompleto: str
    nombres: str
    apellidos: str
    numerodocumento: Optional[int] = None
    tipodocumento: Optional[str] = None
    correo: str
    telefono: Optional[int] = None
    direccion: Optional[str] = None
    ciudad: Optional[str] = None
    estadodecuenta: Optional[str] = None
    fecharegisto: Optional[str] = None
    rol: str = "voluntario"
    esAdmin: bool = False
    meta_anual_horas: int = 20
    horas_acumuladas: int = 0
    total_certificados: int = 0
    total_donaciones: float = 0.0


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileResponse
