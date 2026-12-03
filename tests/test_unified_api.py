import os
from datetime import datetime, timezone

os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_KEY", "test-anon-key")
os.environ.setdefault("SUPABASE_SERVICE_KEY", "test-service-key")
os.environ.setdefault("JWT_SECRET", "test-secret-key-iso25010-2026-abcdefghijkl")

from fastapi.testclient import TestClient  # noqa: E402

from app.api.v1 import (  # noqa: E402
    actividades as actividades_router,
    asistencias as asistencias_router,
    auth as auth_router,
    certificados as certificados_router,
    donaciones as donaciones_router,
    postulaciones as postulaciones_router,
)
from app.core.security import create_access_token, hash_password, verify_password  # noqa: E402
from app.core.utils import calculate_haversine_distance, is_within_geofence  # noqa: E402
from app.main import app  # noqa: E402
from app.services.actividad_service import ActividadService  # noqa: E402
from app.services.asistencia_service import AsistenciaService  # noqa: E402
from app.services.auth_service import AuthService  # noqa: E402
from app.services.certificado_service import CertificadoService  # noqa: E402
from app.services.donacion_service import DonacionService  # noqa: E402
from app.services.voluntario_service import VoluntarioService  # noqa: E402

client = TestClient(app)


# ─── Fakes en memoria solo para pruebas unitarias (sin DB externa) ───────────


class FakeUsuarioRepo:
    def __init__(self):
        self.users = [
            {
                "idusuarios": 1,
                "nombrecompleto": "Luis Fernando Pérez",
                "numerodocumento": 1020304050,
                "tipodocumento": "CC",
                "correo": "luis@correo.com",
                "contrasena": hash_password("123456"),
                "telefono": 3124567890,
                "ciudad": "Bogotá",
                "estadodecuenta": "Activo",
                "fecharegisto": "2026-01-10",
            },
            {
                "idusuarios": 2,
                "nombrecompleto": "Admin Biosferas",
                "numerodocumento": 99999999,
                "tipodocumento": "CC",
                "correo": "admin@fundapp.org",
                "contrasena": hash_password("admin123"),
                "estadodecuenta": "Activo",
                "fecharegisto": "2026-01-01",
            },
        ]

    def find_by_email(self, correo: str):
        return next((u for u in self.users if u["correo"] == correo), None)

    def find_by_id(self, idusuarios: int):
        return next((u for u in self.users if u["idusuarios"] == idusuarios), None)

    def find_by_documento(self, numerodocumento: int, tipodocumento: str):
        return next(
            (
                u
                for u in self.users
                if u["numerodocumento"] == numerodocumento
                and u["tipodocumento"] == tipodocumento
                and u["estadodecuenta"] == "Activo"
            ),
            None,
        )

    def find_by_numero_documento(self, numerodocumento: int):
        return next((u for u in self.users if u["numerodocumento"] == numerodocumento), None)

    def create(self, data: dict):
        new_id = max(u["idusuarios"] for u in self.users) + 1
        row = {"idusuarios": new_id, **data}
        self.users.append(row)
        return row

    def update(self, idusuarios: int, data: dict):
        user = self.find_by_id(idusuarios)
        if not user:
            return {}
        user.update(data)
        return user

    def get_role(self, idusuarios: int) -> str:
        return "admin" if idusuarios == 2 else "voluntario"


class FakeActividadRepo:
    def __init__(self):
        self.items = [
            {
                "idactividades": 10,
                "nombreactividad": "Reforestación Cuenca Alta",
                "descripcion": "Siembra de árboles nativos",
                "fechainicio": "2026-10-15",
                "fechafin": "2026-10-15",
                "ubicaciones_idubicaciones": 1,
                "cuposdisponibles": 20,
                "nombreubicacion": "Vereda El Bosque",
                "direccionubicacion": "Km 5 Vía Norte",
                "latitud": 4.711000,
                "longitud": -74.072100,
                "radio_permitido_metros": 100,
                "categoria": "Reforestación",
            }
        ]

    def find_all(self):
        return list(self.items)

    def find_by_id(self, idactividades: int):
        return next((a for a in self.items if a["idactividades"] == idactividades), None)

    def create(self, data: dict):
        row = {"idactividades": 11, **data}
        self.items.append(row)
        return row


class FakeVoluntarioRepo:
    def __init__(self):
        self.voluntarios = [{"idvoluntarios": 5, "usuarios_idusuarios": 1}]
        self.postulaciones = []

    def get_or_create_voluntario(self, idusuarios: int):
        existing = next((v for v in self.voluntarios if v["usuarios_idusuarios"] == idusuarios), None)
        if existing:
            return existing
        row = {"idvoluntarios": len(self.voluntarios) + 1, "usuarios_idusuarios": idusuarios}
        self.voluntarios.append(row)
        return row

    def find_all_postulaciones(self):
        return list(self.postulaciones)

    def find_postulaciones_by_usuario(self, idusuarios: int):
        return [p for p in self.postulaciones if p["usuarios_idusuarios"] == idusuarios]

    def find_postulacion_existente(self, idvoluntarios: int, idactividad: int):
        return next(
            (
                p
                for p in self.postulaciones
                if p["voluntarios_idvoluntarios"] == idvoluntarios
                and p["actividades_idactividades"] == idactividad
            ),
            None,
        )

    def create_postulacion(self, data: dict):
        row = {
            "idpostulaciones": len(self.postulaciones) + 1,
            "fechapostulacion": "2026-10-01",
            **data,
        }
        self.postulaciones.append(row)
        return row

    def update_estado(self, idpostulaciones: int, estadopostulacion: str):
        for p in self.postulaciones:
            if p["idpostulaciones"] == idpostulaciones:
                p["estadopostulacion"] = estadopostulacion
                return p
        return {}


class FakeAsistenciaRepo:
    def __init__(self):
        self.rows = []

    def find_all(self, idusuarios=None):
        if idusuarios is None:
            return list(self.rows)
        return [r for r in self.rows if r["usuarios_idusuarios"] == idusuarios]

    def find_by_id(self, asistencia_id: str):
        return next((r for r in self.rows if r["id"] == asistencia_id), None)

    def create(self, data: dict):
        self.rows.append(data)
        return data

    def update(self, asistencia_id: str, data: dict):
        row = self.find_by_id(asistencia_id)
        if not row:
            return {}
        row.update(data)
        return row


class FakeDonacionRepo:
    def __init__(self):
        self.rows = []

    def find_all(self):
        return list(self.rows)

    def find_by_usuario(self, idusuarios: int):
        return [r for r in self.rows if r["usuarios_idusuarios"] == idusuarios]

    def find_confirmed_by_usuario(self, idusuarios: int):
        return [r for r in self.rows if r["usuarios_idusuarios"] == idusuarios and r["estadopago"] == "Confirmada"]

    def create_donante(self, proposito: str, idusuarios: int):
        return {"idinvitados": 1, "propositodonacion": proposito, "usuarios_idusuarios": idusuarios}

    def create_donacion(self, data: dict):
        row = {"iddonaciones": len(self.rows) + 1, "fechadonacion": "2026-10-02", **data}
        self.rows.append(row)
        return row


class FakeCertificadoRepo:
    def __init__(self):
        self.rows = []

    def find_all(self):
        return list(self.rows)

    def find_by_usuario(self, idusuarios: int):
        return [r for r in self.rows if r["usuarios_idusuarios"] == idusuarios]

    def create(self, data: dict):
        row = {"idcertificados": len(self.rows) + 1, **data}
        self.rows.append(row)
        return row


# ─── Pruebas de infraestructura, seguridad y documentación ───────────────────


def test_health_and_security_headers():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "healthy"}
    assert "X-Request-ID" in res.headers
    assert "X-Process-Time-Ms" in res.headers
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"


def test_openapi_documentation_includes_web_and_mobile_modules():
    res = client.get("/openapi.json")
    assert res.status_code == 200
    paths = res.json()["paths"]
    for expected_path in [
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/me",
        "/api/v1/actividades/",
        "/api/v1/postulaciones/",
        "/api/v1/asistencias/",
        "/api/v1/donaciones/",
        "/api/v1/certificados/validar",
        "/api/v1/admin/stats",
        "/api/v1/admin/asistencias",
    ]:
        assert expected_path in paths


def test_password_verification_supports_sha256_and_bcrypt():
    sha_hash = hash_password("clave123")
    assert verify_password("clave123", sha_hash) is True
    assert verify_password("otra", sha_hash) is False

    from passlib.context import CryptContext

    bcrypt_hash = CryptContext(schemes=["bcrypt"], deprecated="auto").hash("clave123")
    assert verify_password("clave123", bcrypt_hash) is True


def test_geofencing_haversine():
    dist = calculate_haversine_distance(4.711000, -74.072100, 4.711200, -74.072100)
    assert dist < 50
    assert is_within_geofence(4.711000, -74.072100, 4.711200, -74.072100, 100) is True
    assert is_within_geofence(4.711000, -74.072100, 4.750000, -74.072100, 100) is False


# ─── Pruebas funcionales de extremo a extremo (Web + Móvil unificados) ───────


def test_unified_auth_postulaciones_asistencias_donaciones_certificados(monkeypatch):
    usuario_repo = FakeUsuarioRepo()
    actividad_repo = FakeActividadRepo()
    voluntario_repo = FakeVoluntarioRepo()
    asistencia_repo = FakeAsistenciaRepo()
    donacion_repo = FakeDonacionRepo()
    cert_repo = FakeCertificadoRepo()

    monkeypatch.setattr(
        auth_router,
        "_service",
        lambda: AuthService(usuario_repo, donacion_repo, cert_repo, asistencia_repo),
    )
    monkeypatch.setattr(actividades_router, "_service", lambda: ActividadService(actividad_repo))
    monkeypatch.setattr(
        postulaciones_router,
        "_service",
        lambda: VoluntarioService(voluntario_repo, actividad_repo),
    )
    monkeypatch.setattr(
        asistencias_router,
        "_service",
        lambda: AsistenciaService(asistencia_repo, actividad_repo),
    )
    monkeypatch.setattr(
        donaciones_router,
        "_service",
        lambda: DonacionService(donacion_repo, usuario_repo),
    )
    monkeypatch.setattr(
        certificados_router,
        "_service",
        lambda: CertificadoService(cert_repo, donacion_repo, usuario_repo, voluntario_repo, actividad_repo),
    )

    # 1. Login unificado
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "luis@correo.com", "password": "123456"},
    )
    assert login_res.status_code == 200
    assert login_res.headers.get("Cache-Control") == "no-store"
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Listar actividades con filtro de búsqueda (Móvil + Web)
    act_res = client.get("/api/v1/actividades/", params={"q": "Cuenca"})
    assert act_res.status_code == 200
    assert len(act_res.json()) == 1

    # 3. Postulación a actividad
    post_res = client.post(
        "/api/v1/postulaciones/",
        json={"actividades_idactividades": 10, "comentario": "Listo para ayudar"},
        headers=headers,
    )
    assert post_res.status_code == 201
    assert post_res.json()["estadopostulacion"] == "Pendiente"

    # 4. Check-in GPS fuera de rango debe fallar (400) y dentro del rango debe pasar (201)
    bad_checkin = client.post(
        "/api/v1/asistencias/",
        json={
            "actividades_idactividades": 10,
            "lat_registrada": 4.800000,
            "lng_registrada": -74.072100,
        },
        headers=headers,
    )
    assert bad_checkin.status_code == 400

    ok_checkin = client.post(
        "/api/v1/asistencias/",
        json={
            "actividades_idactividades": 10,
            "lat_registrada": 4.711100,
            "lng_registrada": -74.072100,
            "precision_gps": "Alta",
        },
        headers=headers,
    )
    assert ok_checkin.status_code == 201
    asistencia_id = ok_checkin.json()["id"]

    checkout_res = client.patch(
        f"/api/v1/asistencias/{asistencia_id}",
        json={"pasos_sesion": 4200, "distancia_km": 3.1, "calorias": 180},
        headers=headers,
    )
    assert checkout_res.status_code == 200
    assert checkout_res.json()["pasos_sesion"] == 4200

    # 5. Donación con alias móvil ('creditCard' -> 'Tarjeta Crédito')
    don_res = client.post(
        "/api/v1/donaciones/",
        json={"monto": 50000, "metodopago": "creditCard"},
        headers=headers,
    )
    assert don_res.status_code == 201
    assert don_res.json()["donacion"]["metodopago"] == "Tarjeta Crédito"

    # 6. Emisión de certificado como Admin y validación pública
    admin_token = create_access_token({"sub": "2", "idusuarios": 2, "rol": "admin", "esAdmin": True})
    cert_res = client.post(
        "/api/v1/certificados/",
        json={"usuarios_idusuarios": 1, "actividades_idactividades": 10},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert cert_res.status_code == 201

    val_res = client.post(
        "/api/v1/certificados/validar",
        json={"numerodocumento": 1020304050, "tipodocumento": "CC"},
    )
    assert val_res.status_code == 200
    assert len(val_res.json()["certificados"]) == 1
    assert len(val_res.json()["donaciones"]) == 1

    # 7. /auth/me refleja estadísticas reales acumuladas
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["horas_acumuladas"] == 4
    assert me_data["total_certificados"] == 1
    assert me_data["total_donaciones"] == 50000.0
