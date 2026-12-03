from typing import Optional
from supabase import Client

from app.infrastructure.repositories._utils import first_or_none


class AsistenciaRepository:
    def __init__(self, client: Client):
        self._db = client

    def find_all(self, idusuarios: Optional[int] = None) -> list[dict]:
        query = (
            self._db.schema("public").from_("asistencias")
            .select("*")
        )
        if idusuarios is not None:
            query = query.eq("usuarios_idusuarios", idusuarios)
        res = query.order("check_in_at", desc=True).execute()
        return res.data or []

    def find_by_id(self, asistencia_id: str) -> Optional[dict]:
        res = (
            self._db.schema("public").from_("asistencias")
            .select("*")
            .eq("id", asistencia_id)
            .limit(1)
            .execute()
        )
        return first_or_none(res.data)

    def create(self, data: dict) -> dict:
        res = (
            self._db.schema("public").from_("asistencias")
            .insert(data)
            .execute()
        )
        return first_or_none(res.data) or {}

    def update(self, asistencia_id: str, data: dict) -> dict:
        res = (
            self._db.schema("public").from_("asistencias")
            .update(data)
            .eq("id", asistencia_id)
            .execute()
        )
        return first_or_none(res.data) or {}
