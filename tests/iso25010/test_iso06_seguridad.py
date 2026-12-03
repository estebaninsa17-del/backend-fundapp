"""ISO/IEC 25010 · Seguridad (confidencialidad, integridad, no repudio, responsabilidad, autenticidad)."""
import base64
import json
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.security import hash_password, verify_password
from helpers import defect

CHECKIN = {"actividades_idactividades": 10, "lat_registrada": 4.7110, "lng_registrada": -74.0721}
ACT = {"nombreactividad": "X", "fechainicio": "2026-12-01"}

PROTEGIDOS = [
    ("GET", "/api/v1/auth/me", None), ("PATCH", "/api/v1/auth/me", {"ciudad": "x"}),
    ("GET", "/api/v1/postulaciones/", None), ("POST", "/api/v1/postulaciones/", {"actividades_idactividades": 10}),
    ("GET", "/api/v1/asistencias/", None), ("POST", "/api/v1/asistencias/", CHECKIN),
    ("PATCH", "/api/v1/asistencias/abc", {}), ("GET", "/api/v1/donaciones/", None),
    ("GET", "/api/v1/certificados/", None), ("GET", "/api/v1/certificados/voluntariado", None),
    ("GET", "/api/v1/certificados/donaciones", None), ("GET", "/api/v1/voluntarios/postulaciones", None),
]
SOLO_ADMIN = [
    ("GET", "/api/v1/voluntarios/", None), ("POST", "/api/v1/actividades/", ACT),
    ("PATCH", "/api/v1/actividades/10", {"descripcion": "x"}), ("DELETE", "/api/v1/actividades/10", None),
    ("PATCH", "/api/v1/postulaciones/1/estado", {"estado": "Aprobado"}),
    ("POST", "/api/v1/certificados/", {"usuarios_idusuarios": 1, "actividades_idactividades": 10}),
    ("GET", "/api/v1/admin/stats", None), ("GET", "/api/v1/admin/asistencias", None),
    ("GET", "/api/v1/admin/postulaciones", None),
    ("PATCH", "/api/v1/voluntarios/postulaciones", {"id": 1, "estado": "Aprobado"}),
]


def _b64(d: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()


# ───────────── Autenticidad / control de acceso ─────────────
@pytest.mark.parametrize("m,p,b", PROTEGIDOS)
def test_SE01_endpoints_protegidos_exigen_token(env, m, p, b):
    assert env.client.request(m, p, json=b).status_code == 401


@pytest.mark.parametrize("m,p,b", SOLO_ADMIN)
def test_SE02_rbac_voluntario_recibe_403_y_anonimo_401(env, m, p, b):
    assert env.client.request(m, p, json=b, headers=env.vol()).status_code == 403
    assert env.client.request(m, p, json=b).status_code == 401


def test_SE03_token_expirado_rechazado(env):
    s = get_settings()
    viejo = jwt.encode({"sub": "1", "idusuarios": 1, "rol": "voluntario",
                        "exp": datetime.now(timezone.utc) - timedelta(hours=1)}, s.jwt_secret, algorithm=s.jwt_algorithm)
    assert env.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {viejo}"}).status_code == 401


def test_SE04_token_firmado_con_otro_secreto_rechazado(env):
    falso = jwt.encode({"sub": "2", "idusuarios": 2, "rol": "admin", "esAdmin": True,
                        "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, "otro-secreto", algorithm="HS256")
    assert env.client.get("/api/v1/admin/asistencias", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_SE05_payload_alterado_con_firma_original_rechazado(env):
    h, _p, sig = env.token(1).split(".")
    escalado = _b64({"sub": "2", "idusuarios": 2, "rol": "admin", "esAdmin": True, "exp": 9999999999})
    r = env.client.get("/api/v1/admin/asistencias", headers={"Authorization": f"Bearer {h}.{escalado}.{sig}"})
    assert r.status_code == 401


def test_SE06_algoritmo_none_rechazado(env):
    tok = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64({'sub': '2', 'idusuarios': 2, 'rol': 'admin', 'esAdmin': True})}."
    assert env.client.get("/api/v1/admin/asistencias", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


@pytest.mark.parametrize("basura", ["abc", "a.b.c", "Bearer", "", "null", "x" * 5000])
def test_SE07_tokens_basura_nunca_causan_500(env, basura):
    assert env.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {basura}"}).status_code == 401


# ───────────── Confidencialidad / IDOR / asignación masiva ─────────────
def test_SE08_idor_postulaciones_y_certificados_ajenos(env):
    for ruta in ("/api/v1/postulaciones/usuario/4", "/api/v1/certificados/usuario/4"):
        assert env.client.get(ruta, headers=env.vol()).status_code == 403
        assert env.client.get(ruta, headers=env.admin()).status_code == 200


def test_SE09_filtro_usuario_id_no_permite_ver_datos_ajenos(env):
    env.client.post("/api/v1/postulaciones/", headers=env.auth(4), json={"actividades_idactividades": 10})
    r = env.client.get("/api/v1/postulaciones/?usuario_id=4", headers=env.vol())
    assert r.json() == []


def test_SE10_registro_no_permite_autoasignarse_admin(env):
    r = env.client.post("/api/v1/auth/register", json={
        "nombrecompleto": "Mal Actor", "numerodocumento": "777", "email": "mal@correo.com",
        "password": "Segura#2026", "rol": "admin", "esAdmin": True})
    assert r.status_code == 201 and r.json()["user"]["rol"] == "voluntario" and r.json()["user"]["esAdmin"] is False
    tok = r.json()["access_token"]
    assert env.client.get("/api/v1/admin/asistencias", headers={"Authorization": f"Bearer {tok}"}).status_code == 403


def test_SE11_patch_perfil_ignora_campos_sensibles(env):
    env.client.patch("/api/v1/auth/me", headers=env.vol(),
                     json={"correo": "robado@x.com", "estadodecuenta": "Admin", "contrasena": "1", "ciudad": "Cali"})
    u = env.repos.usuario.find_by_id(1)
    assert u["correo"] == "luis@correo.com" and u["estadodecuenta"] == "Activo" and u["ciudad"] == "Cali"


def test_SE12_contrasena_nunca_viaja_en_respuestas(env):
    textos = [
        env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com", "password": "123456"}).text,
        env.client.get("/api/v1/auth/me", headers=env.vol()).text,
        env.client.post("/api/v1/certificados/validar", json={"numerodocumento": 1020304050, "tipodocumento": "CC"}).text,
    ]
    assert all("contrasena" not in t and hash_password("123456") not in t for t in textos)


@pytest.mark.parametrize("payload", ["' OR '1'='1", "<script>alert(1)</script>", "../../etc/passwd", "'; DROP TABLE usuarios;--"])
def test_SE13_entradas_maliciosas_no_rompen_la_api(env, payload):
    r = env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com", "password": payload})
    assert r.status_code == 401
    assert env.client.get("/api/v1/actividades/", params={"q": payload}).status_code == 200


# ───────────── Criptografía y credenciales ─────────────
def test_SE14_verificacion_de_contrasenas():
    from passlib.context import CryptContext
    assert verify_password("a", hash_password("a")) and not verify_password("b", hash_password("a"))
    assert verify_password("a", CryptContext(schemes=["bcrypt"]).hash("a"))
    assert not verify_password("a", "") and not verify_password("a", "$2b$basura")


def test_SE15_arranque_falla_rapido_sin_configuracion(monkeypatch):
    for k in ("SUPABASE_URL", "SUPABASE_KEY", "JWT_SECRET"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


# ───────────── Cabeceras y limitación de tasa ─────────────
@pytest.mark.parametrize("ruta,metodo", [("/health", "get"), ("/api/v1/auth/me", "get"), ("/no-existe", "get")])
def test_SE16_cabeceras_de_seguridad_en_cualquier_respuesta(env, ruta, metodo):
    h = getattr(env.client, metodo)(ruta).headers
    assert h["X-Content-Type-Options"] == "nosniff" and h["X-Frame-Options"] == "DENY"
    assert h["Referrer-Policy"] and h["X-Request-ID"]


def test_SE17_auth_no_se_cachea(env):
    assert env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com", "password": "123456"}).headers["Cache-Control"] == "no-store"


def test_SE18_rate_limit_en_login_devuelve_429_tras_30_intentos(env):
    codigos = [env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com", "password": "mala"}).status_code
               for _ in range(31)]
    assert codigos[:30] == [401] * 30 and codigos[30] == 429


# ═════════════ DEFECTOS CONFIRMADOS POR ANÁLISIS ═════════════
class TestDefectosSeguridad:
    def test_SED12_hash_con_sal(self):
        primero = hash_password("misma-clave")
        segundo = hash_password("misma-clave")
        assert primero != segundo

    def test_SED13_validacion_publica_no_expone_pii(self, env):
        u = env.client.post("/api/v1/certificados/validar",
                            json={"numerodocumento": 1020304050, "tipodocumento": "CC"}).json()["usuario"]
        assert not ({"correo", "telefono", "direccion", "numerodocumento"} & set(u))

    def test_SED14_politica_de_contrasena(self, env):
        r = env.client.post("/api/v1/auth/register", json={
            "nombrecompleto": "Clave Debil", "numerodocumento": "888", "email": "debil@correo.com", "password": "1"})
        assert r.status_code == 422

    @defect("D-15 Latitud/longitud sin validar rango (lat=999 aceptada)", "Baja")
    def test_SED15_coordenadas_fuera_de_rango(self, env):
        r = env.client.post("/api/v1/asistencias/", headers=env.vol(),
                            json={**CHECKIN, "lat_registrada": 999, "lng_registrada": -999})
        assert r.status_code == 422

    @defect("D-16 Rate limit solo cubre login/registro; /certificados/validar permite enumerar documentos", "Media")
    def test_SED16_validar_certificados_con_limitacion_de_tasa(self, env):
        codigos = {env.client.post("/api/v1/certificados/validar", json={"numerodocumento": n, "tipodocumento": "CC"}).status_code
                   for n in range(100, 140)}
        assert 429 in codigos

    @defect("D-17 X-Request-ID del cliente se refleja sin validar longitud/formato", "Baja")
    def test_SED17_request_id_acotado(self, env):
        r = env.client.get("/health", headers={"X-Request-ID": "A" * 500})
        assert len(r.headers["X-Request-ID"]) <= 128

    @defect("D-18 Donación queda 'Confirmada' al instante sin verificación de pago", "Media")
    def test_SED18_donacion_no_se_autoconfirma(self, env):
        r = env.client.post("/api/v1/donaciones/", headers=env.vol(), json={"monto": 1_000_000, "metodopago": "PSE"})
        assert r.json()["donacion"]["estadopago"] != "Confirmada"

    def test_SED19_secreto_jwt_debil_rechazado(self):
        base = dict(supabase_url="https://x.supabase.co", supabase_key="k", _env_file=None)
        for debil in ("cambia-este-secreto-por-uno-seguro", "abc"):
            with pytest.raises(ValidationError):
                Settings(jwt_secret=debil, **base)

    @defect("D-20 Respuestas 500 no incluyen cabeceras de seguridad (las genera ServerErrorMiddleware, fuera de la pila)", "Baja")
    def test_SED20_cabeceras_tambien_en_500(self, env, monkeypatch):
        from app.api.v1 import actividades as r_act

        class Explota:
            def get_all(self, **_kw):
                raise RuntimeError("x")

        monkeypatch.setattr(r_act, "_service", lambda: Explota())
        r = env.client.get("/api/v1/actividades/")
        assert r.status_code == 500 and r.headers.get("X-Content-Type-Options") == "nosniff"
