from typing import Optional
from fastapi import APIRouter, Query

from app.core.dependencies import AdminUser
from app.domain.schemas.actividad import (
    ActividadResponse,
    CreateActividadDTO,
    UpdateActividadDTO,
)
from app.infrastructure.repositories.actividad_repository import ActividadRepository
from app.infrastructure.supabase_client import get_supabase_admin
from app.services.actividad_service import ActividadService

router = APIRouter(prefix="/actividades", tags=["Actividades"])


def _service() -> ActividadService:
    return ActividadService(ActividadRepository(get_supabase_admin()))


@router.get("/", response_model=list[ActividadResponse], summary="Listar actividades (público)")
def list_actividades(
    q: Optional[str] = Query(None, description="Buscar por nombre, descripción o ubicación"),
    categoria: Optional[str] = Query(None, description="Filtrar por categoría"),
):
    return _service().get_all(q=q, categoria=categoria)


@router.get("/{idactividades}", response_model=ActividadResponse, summary="Obtener actividad por ID")
def get_actividad(idactividades: int):
    return _service().get_by_id(idactividades)


@router.post("/", response_model=ActividadResponse, status_code=201, summary="Crear actividad [Admin]")
def create_actividad(dto: CreateActividadDTO, admin: AdminUser):
    return _service().create(dto)


@router.patch("/{idactividades}", response_model=ActividadResponse, summary="Actualizar actividad [Admin]")
def update_actividad(idactividades: int, dto: UpdateActividadDTO, admin: AdminUser):
    return _service().update(idactividades, dto)


@router.delete("/{idactividades}", summary="Eliminar actividad [Admin]")
def delete_actividad(idactividades: int, admin: AdminUser):
    return _service().delete(idactividades)
