import logging
from typing import Optional
from postgrest.exceptions import APIError
from supabase import Client

from app.infrastructure.repositories._utils import first_or_none

logger = logging.getLogger("fundapp.actividad_repository")

_CORE_ACTIVIDAD_COLUMNS = {
    "nombreactividad",
    "descripcion",
    "fechainicio",
    "fechafin",
    "ubicaciones_idubicaciones",
    "cuposdisponibles",
}


class ActividadRepository:
    def __init__(self, client: Client):
        self._db = client

    def find_all(self) -> list[dict]:
        res = (
            self._db.schema("voluntariado").from_("actividades")
            .select("*")
            .order("fechainicio", desc=True)
            .execute()
        )
        rows = res.data or []
        self._enrich_with_locations(rows)
        return rows

    def find_by_id(self, idactividades: int) -> Optional[dict]:
        res = (
            self._db.schema("voluntariado").from_("actividades")
            .select("*")
            .eq("idactividades", idactividades)
            .limit(1)
            .execute()
        )
        row = first_or_none(res.data)
        if not row:
            return None
        self._enrich_with_locations([row])
        return row

    def _enrich_with_locations(self, rows: list[dict]) -> None:
        """Enriquece actividades con nombreubicacion y direccionubicacion desde la vista."""
        if not rows:
            return
        try:
            view_res = (
                self._db.schema("voluntariado").from_("vw_actividadesconubicacion")
                .select("idactividades, nombreubicacion, direccionubicacion, cuposdisponibles")
                .execute()
            )
            by_id = {r["idactividades"]: r for r in (view_res.data or []) if "idactividades" in r}
            for row in rows:
                extra = by_id.get(row.get("idactividades"))
                if extra:
                    row.setdefault("nombreubicacion", extra.get("nombreubicacion"))
                    row.setdefault("direccionubicacion", extra.get("direccionubicacion"))
                    if row.get("cuposdisponibles") is None:
                        row["cuposdisponibles"] = extra.get("cuposdisponibles")
        except Exception as exc:
            # Si la vista no está disponible en un entorno de prueba, conservamos los datos base
            logger.warning("Vista vw_actividadesconubicacion no disponible: %s", exc)

    def _filter_core(self, data: dict) -> dict:
        return {k: v for k, v in data.items() if k in _CORE_ACTIVIDAD_COLUMNS}

    def create(self, data: dict) -> dict:
        try:
            res = (
                self._db.schema("voluntariado").from_("actividades")
                .insert(data)
                .execute()
            )
        except APIError as exc:
            err = str(exc).lower()
            if "pgrst204" in err or "column" in err:
                res = (
                    self._db.schema("voluntariado").from_("actividades")
                    .insert(self._filter_core(data))
                    .execute()
                )
            else:
                raise
        row = first_or_none(res.data) or {}
        if row:
            self._enrich_with_locations([row])
        return row

    def update(self, idactividades: int, data: dict) -> dict:
        try:
            res = (
                self._db.schema("voluntariado").from_("actividades")
                .update(data)
                .eq("idactividades", idactividades)
                .execute()
            )
        except APIError as exc:
            err = str(exc).lower()
            if "pgrst204" in err or "column" in err:
                core_data = self._filter_core(data)
                if not core_data:
                    return self.find_by_id(idactividades) or {}
                res = (
                    self._db.schema("voluntariado").from_("actividades")
                    .update(core_data)
                    .eq("idactividades", idactividades)
                    .execute()
                )
            else:
                raise
        row = first_or_none(res.data) or {}
        if row:
            self._enrich_with_locations([row])
        return row

    def delete(self, idactividades: int) -> bool:
        self._db.schema("voluntariado").from_("actividades").delete().eq(
            "idactividades", idactividades
        ).execute()
        return True
