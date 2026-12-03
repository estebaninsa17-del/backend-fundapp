from supabase import Client

from app.infrastructure.repositories._utils import first_or_none


class CertificadoRepository:
    def __init__(self, client: Client):
        self._db = client

    def find_all(self) -> list[dict]:
        res = (
            self._db.schema("voluntariado").from_("certificados")
            .select("*")
            .order("idcertificados", desc=True)
            .execute()
        )
        return res.data or []

    def find_by_usuario(self, idusuarios: int) -> list[dict]:
        res = (
            self._db.schema("voluntariado").from_("certificados")
            .select("*")
            .eq("usuarios_idusuarios", idusuarios)
            .order("idcertificados", desc=True)
            .execute()
        )
        return res.data or []

    def create(self, data: dict) -> dict:
        res = (
            self._db.schema("voluntariado").from_("certificados")
            .insert(data)
            .execute()
        )
        return first_or_none(res.data) or {}
