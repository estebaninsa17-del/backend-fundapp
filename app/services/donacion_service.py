import time
from fastapi import HTTPException, status

from app.domain.schemas.donacion import CreateDonacionDTO
from app.infrastructure.repositories.donacion_repository import DonacionRepository
from app.infrastructure.repositories.usuario_repository import UsuarioRepository


class DonacionService:
    def __init__(self, donacion_repo: DonacionRepository, usuario_repo: UsuarioRepository):
        self._donaciones = donacion_repo
        self._usuarios = usuario_repo

    def get_all(self) -> list[dict]:
        return self._donaciones.find_all()

    def get_by_usuario(self, idusuarios: int) -> list[dict]:
        return self._donaciones.find_by_usuario(idusuarios)

    def create(self, dto: CreateDonacionDTO, idusuarios: int | None) -> dict:
        if idusuarios is None:
            if not dto.correo or not dto.nombrecompleto:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="nombrecompleto y correo son requeridos para donantes invitados",
                )
            email_clean = str(dto.correo).strip().lower()
            existing = self._usuarios.find_by_email(email_clean)
            if existing:
                idusuarios = existing["idusuarios"]
            else:
                new_user = self._usuarios.create(
                    {
                        "nombrecompleto": dto.nombrecompleto.strip(),
                        "numerodocumento": int(time.time()),
                        "tipodocumento": "CC",
                        "correo": email_clean,
                        "contrasena": "invitado_sin_contrasena",
                        "estadodecuenta": "Activo",
                    }
                )
                idusuarios = new_user["idusuarios"]

        proposito = dto.propositodonacion or "Donación voluntaria general"
        donante = self._donaciones.create_donante(proposito, idusuarios)

        donacion = self._donaciones.create_donacion(
            {
                "monto": int(round(dto.monto)),
                "metodopago": dto.metodopago.value,
                "anonima": "Si" if dto.anonima else "No",
                "estadopago": "Confirmada",
                "usuarios_idusuarios": idusuarios,
                "donante_idinvitados": donante["idinvitados"],
            }
        )
        return {
            "iddonaciones": donacion["iddonaciones"],
            "mensaje": "Donación procesada correctamente",
            "donacion": donacion,
        }

    def get_stats(self) -> dict:
        return self._donaciones.get_stats()
