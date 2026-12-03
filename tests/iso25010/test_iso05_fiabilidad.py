"""ISO/IEC 25010 · Fiabilidad (madurez, disponibilidad, tolerancia a fallos, recuperabilidad)."""
from types import SimpleNamespace

import pytest
from postgrest.exceptions import APIError

from app import main as main_module
from app.api.v1 import actividades as r_act
from helpers import defect


class _Chain:
    """Imita la cadena fluida del cliente Supabase."""
    def __getattr__(self, name):
        return lambda *a, **k: self

    def execute(self):
        return SimpleNamespace(data=[{"idroles": 1}])


class _DbCaida:
    def schema(self, *_a):
        raise ConnectionError("db down")


def test_FI01_liveness_y_root(env):
    assert env.client.get("/health").json() == {"status": "healthy"}
    assert env.client.get("/").json()["status"] == "online"


def test_FI02_readiness_ok_con_base_de_datos_disponible(env, monkeypatch):
    monkeypatch.setattr(main_module, "get_supabase_admin", lambda: _Chain())
    r = env.client.get("/ready")
    assert r.status_code == 200 and r.json() == {"status": "ready", "database": "connected"}


def test_FI03_readiness_degrada_a_503_sin_base_de_datos(env, monkeypatch):
    monkeypatch.setattr(main_module, "get_supabase_admin", lambda: _DbCaida())
    r = env.client.get("/ready")
    assert r.status_code == 503 and r.json()["status"] == "degraded"
    assert "db down" not in r.text            # no filtra detalles internos


def test_FI04_excepcion_no_controlada_devuelve_500_limpio(env, monkeypatch):
    class Explota:
        def get_all(self, **_kw):
            raise RuntimeError("SECRETO-INTERNO-123")

    monkeypatch.setattr(r_act, "_service", lambda: Explota())
    r = env.client.get("/api/v1/actividades/", headers={"X-Request-ID": "trace-500"})
    assert r.status_code == 500
    b = r.json()
    assert b["error_code"] == "INTERNAL_SERVER_ERROR" and b["request_id"] == "trace-500"
    assert "SECRETO-INTERNO" not in r.text and "Traceback" not in r.text


CASOS_BD = [
    ("23505", "duplicate key", "Key (numerodocumento)=(1) already exists.", 409, "DUPLICATE_DOCUMENT"),
    ("23505", "duplicate key", "Key (correo)=(a) already exists.", 409, "DUPLICATE_EMAIL"),
    ("23505", "x", "y", 409, "DUPLICATE_RECORD"),
    ("23503", "fk", "", 409, "FOREIGN_KEY_VIOLATION"),
    ("23502", "null value", "", 400, "MISSING_REQUIRED_FIELD"),
    ("23514", "check constraint", "", 400, "CHECK_CONSTRAINT_VIOLATION"),
    ("XX000", "boom", "", 500, "DATABASE_ERROR"),
]


@pytest.mark.parametrize("code,msg,det,status,error_code", CASOS_BD)
def test_FI05_traduccion_de_errores_de_base_de_datos(code, msg, det, status, error_code):
    exc = SimpleNamespace(code=code, message=msg, details=det, hint=None)
    assert main_module._friendly_database_error(exc)[:3:2] == (status, error_code)


def test_FI06_apierror_real_de_postgrest_llega_como_409(env, monkeypatch):
    err = APIError({"message": 'duplicate key value violates unique constraint "usuarios_correo_key"',
                    "code": "23505", "details": "Key (correo)=(a@b.co) already exists.", "hint": None})

    class Duplicado:
        def get_all(self, **_kw):
            raise err

    monkeypatch.setattr(r_act, "_service", lambda: Duplicado())
    r = env.client.get("/api/v1/actividades/")
    assert r.status_code == 409 and r.json()["error_code"] == "DUPLICATE_EMAIL"


def test_FI07_json_malformado_no_provoca_500(env):
    r = env.client.post("/api/v1/auth/login", content=b"{no es json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and r.json()["error_code"] == "VALIDATION_ERROR"


def test_FI08_cuerpo_vacio_y_tipos_incorrectos_422(env):
    assert env.client.post("/api/v1/auth/login").status_code == 422
    assert env.client.post("/api/v1/auth/login", json={"email": 123, "password": ["x"]}).status_code == 422


def test_FI09_login_tolera_fallo_de_estadisticas(env, monkeypatch):
    def falla(_id):
        raise RuntimeError("tabla de donaciones caída")

    monkeypatch.setattr(env.repos.donacion, "find_confirmed_by_usuario", falla)
    assert env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com", "password": "123456"}).status_code == 200


def test_FI10_request_id_se_propaga_a_errores(env):
    r = env.client.get("/api/v1/actividades/9999", headers={"X-Request-ID": "abc-123"})
    assert r.headers["X-Request-ID"] == "abc-123" and r.json()["request_id"] == "abc-123"


def test_FI11_300_peticiones_seguidas_sin_degradacion(env):
    assert {env.client.get("/health").status_code for _ in range(300)} == {200}


def test_FI12_ruta_inexistente_y_metodo_no_permitido(env):
    assert env.client.get("/no-existe").status_code == 404
    assert env.client.delete("/health").status_code == 405


@defect("D-11 Excepciones tragadas con 'except Exception: pass' ocultan fallos de BD (estadísticas del perfil en 0)", "Media")
def test_FID11_fallo_de_estadisticas_se_registra_en_log(env, monkeypatch, caplog):
    import logging

    def falla(_id):
        raise RuntimeError("tabla de donaciones caída")

    monkeypatch.setattr(env.repos.donacion, "find_confirmed_by_usuario", falla)
    env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com", "password": "123456"})
    assert any(r.levelno >= logging.WARNING for r in caplog.records)
