from fastapi import HTTPException, status

from app.domain.schemas.certificado import CreateCertificadoDTO
from app.infrastructure.repositories.actividad_repository import ActividadRepository
from app.infrastructure.repositories.certificado_repository import CertificadoRepository
from app.infrastructure.repositories.donacion_repository import DonacionRepository
from app.infrastructure.repositories.usuario_repository import UsuarioRepository
from app.infrastructure.repositories.voluntario_repository import VoluntarioRepository


class CertificadoService:
    def __init__(
        self,
        cert_repo: CertificadoRepository,
        donacion_repo: DonacionRepository,
        usuario_repo: UsuarioRepository,
        voluntario_repo: VoluntarioRepository | None = None,
        actividad_repo: ActividadRepository | None = None,
    ):
        self._certs = cert_repo
        self._donaciones = donacion_repo
        self._usuarios = usuario_repo
        self._voluntarios = voluntario_repo
        self._actividades = actividad_repo

    def get_all(self) -> list[dict]:
        return self._certs.find_all()

    def get_certificados_voluntario(self, idusuarios: int) -> list[dict]:
        return self._certs.find_by_usuario(idusuarios)

    def get_certificados_donacion(self, idusuarios: int) -> list[dict]:
        return self._donaciones.find_confirmed_by_usuario(idusuarios)

    def create(self, dto: CreateCertificadoDTO) -> dict:
        usuario = self._usuarios.find_by_id(dto.usuarios_idusuarios)
        if not usuario:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuario no encontrado",
            )

        actividad = (
            self._actividades.find_by_id(dto.actividades_idactividades)
            if self._actividades
            else None
        )
        if self._actividades and not actividad:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Actividad no encontrada",
            )

        if not self._voluntarios:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Repositorio de voluntarios no configurado",
            )

        voluntario = self._voluntarios.get_or_create_voluntario(dto.usuarios_idusuarios)
        nombre_voluntario = dto.nombrevoluntario or usuario.get("nombrecompleto", "Voluntario")
        actividad_nombre = dto.actividadasociada or (
            actividad.get("nombreactividad") if actividad else "Actividad de Voluntariado"
        )

        return self._certs.create(
            {
                "nombrevoluntario": nombre_voluntario,
                "actividadasociada": actividad_nombre,
                "voluntarios_idvoluntarios": voluntario["idvoluntarios"],
                "voluntarios_usuarios_idusuarios": dto.usuarios_idusuarios,
                "usuarios_idusuarios": dto.usuarios_idusuarios,
                "actividades_idactividades": dto.actividades_idactividades,
            }
        )

    def validar_por_documento(self, numerodocumento: int, tipodocumento: str) -> dict:
        """Valida certificados públicos exponiendo solo datos no sensibles del usuario."""
        usuario = self._usuarios.find_by_documento(numerodocumento, tipodocumento)
        if not usuario:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuario no encontrado o inactivo",
            )

        certificados = self._certs.find_by_usuario(usuario["idusuarios"])
        donaciones = self._donaciones.find_confirmed_by_usuario(usuario["idusuarios"])
        usuario_publico = {
            "nombrecompleto": usuario.get("nombrecompleto"),
            "estadodecuenta": usuario.get("estadodecuenta"),
        }

        return {"usuario": usuario_publico, "certificados": certificados, "donaciones": donaciones}
