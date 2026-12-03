from typing import Optional
from supabase import Client

from app.infrastructure.repositories._utils import first_or_none


class VoluntarioRepository:
    def __init__(self, client: Client):
        self._db = client

    # ── Voluntarios ──────────────────────────────────────────────────────────

    def find_voluntario_by_usuario(self, idusuarios: int) -> Optional[dict]:
        res = (
            self._db.schema("voluntariado").from_("voluntarios")
            .select("idvoluntarios, usuarios_idusuarios")
            .eq("usuarios_idusuarios", idusuarios)
            .limit(1)
            .execute()
        )
        return first_or_none(res.data)

    def create_voluntario(self, idusuarios: int) -> dict:
        res = (
            self._db.schema("voluntariado").from_("voluntarios")
            .insert({"usuarios_idusuarios": idusuarios, "usuarios_idusuarios_ref": idusuarios})
            .execute()
        )
        return first_or_none(res.data) or {}

    def get_or_create_voluntario(self, idusuarios: int) -> dict:
        voluntario = self.find_voluntario_by_usuario(idusuarios)
        if voluntario:
            return voluntario
        return self.create_voluntario(idusuarios)

    def list_all(self) -> list[dict]:
        res = (
            self._db.schema("voluntariado").from_("voluntarios")
            .select("*")
            .execute()
        )
        return res.data or []

    def count_all(self) -> int:
        res = (
            self._db.schema("voluntariado").from_("voluntarios")
            .select("idvoluntarios")
            .execute()
        )
        return len(res.data or [])

    # ── Postulaciones ────────────────────────────────────────────────────────

    def find_all_postulaciones(self) -> list[dict]:
        res = (
            self._db.schema("voluntariado").from_("postulaciones")
            .select("*")
            .order("idpostulaciones", desc=True)
            .execute()
        )
        return res.data or []

    def count_all_postulaciones(self) -> int:
        res = (
            self._db.schema("voluntariado").from_("postulaciones")
            .select("idpostulaciones")
            .execute()
        )
        return len(res.data or [])

    def find_postulaciones_by_usuario(self, idusuarios: int) -> list[dict]:
        res = (
            self._db.schema("voluntariado").from_("postulaciones")
            .select("*")
            .eq("usuarios_idusuarios", idusuarios)
            .order("idpostulaciones", desc=True)
            .execute()
        )
        return res.data or []

    def find_postulaciones_by_voluntario(self, idvoluntarios: int) -> list[dict]:
        res = (
            self._db.schema("voluntariado").from_("postulaciones")
            .select("*")
            .eq("voluntarios_idvoluntarios", idvoluntarios)
            .order("idpostulaciones", desc=True)
            .execute()
        )
        return res.data or []

    def find_postulacion_by_id(self, idpostulaciones: int) -> Optional[dict]:
        res = (
            self._db.schema("voluntariado").from_("postulaciones")
            .select("*")
            .eq("idpostulaciones", idpostulaciones)
            .limit(1)
            .execute()
        )
        return first_or_none(res.data)

    def find_postulacion_existente(self, idvoluntarios: int, idactividad: int) -> Optional[dict]:
        res = (
            self._db.schema("voluntariado").from_("postulaciones")
            .select("idpostulaciones")
            .eq("voluntarios_idvoluntarios", idvoluntarios)
            .eq("actividades_idactividades", idactividad)
            .limit(1)
            .execute()
        )
        return first_or_none(res.data)

    def create_postulacion(self, data: dict) -> dict:
        res = (
            self._db.schema("voluntariado").from_("postulaciones")
            .insert(data)
            .execute()
        )
        return first_or_none(res.data) or {}

    def update_estado(self, idpostulaciones: int, estadopostulacion: str) -> dict:
        res = (
            self._db.schema("voluntariado").from_("postulaciones")
            .update({"estadopostulacion": estadopostulacion})
            .eq("idpostulaciones", idpostulaciones)
            .execute()
        )
        return first_or_none(res.data) or {}
