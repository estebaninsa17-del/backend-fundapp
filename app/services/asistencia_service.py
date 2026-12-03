import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.core.dependencies import get_user_id, is_admin_payload
from app.core.utils import calculate_haversine_distance
from app.domain.schemas.asistencia import CheckInDTO, CheckOutDTO
from app.infrastructure.repositories.actividad_repository import ActividadRepository
from app.infrastructure.repositories.asistencia_repository import AsistenciaRepository


class AsistenciaService:
    def __init__(
        self,
        repo: AsistenciaRepository,
        actividad_repo: ActividadRepository,
    ):
        self._repo = repo
        self._actividades = actividad_repo

    def list_asistencias(self, current_user: dict, filtro_usuario_id: int | None) -> list[dict]:
        if is_admin_payload(current_user):
            return self._repo.find_all(idusuarios=filtro_usuario_id)
        return self._repo.find_all(idusuarios=get_user_id(current_user))

    def check_in(self, current_user: dict, dto: CheckInDTO) -> dict:
        requester_id = get_user_id(current_user)
        target_user_id = (
            dto.usuarios_idusuarios
            if is_admin_payload(current_user) and dto.usuarios_idusuarios is not None
            else requester_id
        )

        actividad = self._actividades.find_by_id(dto.actividades_idactividades)
        if not actividad:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Actividad no encontrada",
            )

        lat_act = actividad.get("latitud")
        lng_act = actividad.get("longitud")
        radio_permitido = actividad.get("radio_permitido_metros")
        if lat_act is None or lng_act is None or radio_permitido is None or int(radio_permitido) <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La actividad no tiene geocerca configurada (coordenadas y radio permitidos).",
            )

        distancia_metros = int(
            calculate_haversine_distance(
                dto.lat_registrada,
                dto.lng_registrada,
                float(lat_act),
                float(lng_act),
            )
        )

        if distancia_metros > int(radio_permitido):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Fuera del rango permitido ({distancia_metros}m vs "
                    f"{int(radio_permitido)}m permitidos)."
                ),
            )

        record = {
            "id": str(uuid.uuid4()),
            "usuarios_idusuarios": target_user_id,
            "actividades_idactividades": dto.actividades_idactividades,
            "postulaciones_idpostulaciones": dto.postulaciones_idpostulaciones,
            "lat_registrada": dto.lat_registrada,
            "lng_registrada": dto.lng_registrada,
            "distancia_metros": distancia_metros,
            "precision_gps": dto.precision_gps,
            "check_in_at": datetime.now(timezone.utc).isoformat(),
            "pasos_sesion": 0,
            "distancia_km": 0.0,
            "calorias": 0,
        }
        return self._repo.create(record)

    def check_out(self, asistencia_id: str, current_user: dict, dto: CheckOutDTO) -> dict:
        existing = self._repo.find_by_id(asistencia_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Registro de asistencia no encontrado",
            )

        if not is_admin_payload(current_user):
            owner_id = existing.get("usuarios_idusuarios")
            if owner_id is not None and int(owner_id) != get_user_id(current_user):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="No puedes cerrar la asistencia de otro usuario",
                )

        update_fields = {
            "check_out_at": datetime.now(timezone.utc).isoformat(),
            "pasos_sesion": dto.pasos_sesion,
            "distancia_km": dto.distancia_km,
            "calorias": dto.calorias,
            "foto_evidencia_url": dto.foto_evidencia_url,
        }
        return self._repo.update(asistencia_id, update_fields)
