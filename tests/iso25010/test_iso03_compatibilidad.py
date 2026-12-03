"""ISO/IEC 25010 · Compatibilidad (coexistencia e interoperabilidad Web ↔ Móvil)."""
import pytest

NECESARIAS = ["/api/v1/auth/login", "/api/v1/auth/register", "/api/v1/auth/me", "/api/v1/actividades/",
              "/api/v1/postulaciones/", "/api/v1/asistencias/", "/api/v1/donaciones/",
              "/api/v1/certificados/validar", "/api/v1/admin/stats", "/health", "/ready"]


def test_CO01_openapi_valido_y_completo(env):
    spec = env.client.get("/openapi.json").json()
    assert spec["openapi"].startswith("3.")
    for p in NECESARIAS:
        assert p in spec["paths"], p


def test_CO02_toda_operacion_documenta_respuesta_exitosa(env):
    spec = env.client.get("/openapi.json").json()
    for path, ops in spec["paths"].items():
        for metodo, op in ops.items():
            assert any(c.startswith("2") for c in op["responses"]), f"{metodo.upper()} {path}"


def test_CO03_alias_web_y_movil_de_actividades_equivalentes(env):
    web = {"nombreactividad": "Taller", "fechainicio": "2026-12-01", "cuposdisponibles": 9}
    movil = {"titulo": "Taller", "fecha": "2026-12-01", "cupos_totales": 9}
    a = env.client.post("/api/v1/actividades/", headers=env.admin(), json=web).json()
    b = env.client.post("/api/v1/actividades/", headers=env.admin(), json=movil).json()
    for k in ("nombreactividad", "fechainicio", "cuposdisponibles"):
        assert a[k] == b[k]


@pytest.mark.parametrize("alias,canonico", [("nequi", "Nequi"), ("Tarjeta Débito", "Tarjeta Débito"),
                                            ("debit-card", "Tarjeta Débito"), ("credit_card", None),
                                            ("tarjeta_credito", "Tarjeta Crédito"), ("PSE", "PSE"),
                                            ("Nequi Daviplata", "Nequi"), ("efectivo", "Efectivo")])
def test_CO04_alias_de_metodo_de_pago(env, alias, canonico):
    r = env.client.post("/api/v1/donaciones/", headers=env.vol(), json={"monto": 100, "metodopago": alias})
    if canonico is None:           # alias no soportado: debe rechazarse limpiamente, nunca 500
        assert r.status_code == 422
    else:
        assert r.status_code == 201 and r.json()["donacion"]["metodopago"] == canonico


def test_CO05_rutas_legacy_del_frontend_web_siguen_vivas(env):
    h = env.vol()
    assert env.client.post("/api/v1/voluntarios/postulaciones", headers=h,
                           json={"actividades_idactividades": 10}).status_code == 201
    assert len(env.client.get("/api/v1/voluntarios/postulaciones", headers=h).json()) == 1
    r = env.client.patch("/api/v1/voluntarios/postulaciones", headers=env.admin(), json={"id": 1, "estado": "Aprobado"})
    assert r.status_code == 200 and r.json()["estadopostulacion"] == "Aprobado"


@pytest.mark.parametrize("origen", ["capacitor://localhost", "ionic://localhost", "http://localhost:5173",
                                    "https://fund-app-ashen.vercel.app"])
def test_CO06_cors_preflight_para_web_y_movil(env, origen):
    r = env.client.options("/api/v1/auth/login", headers={
        "Origin": origen, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] in ("*", origen)
    assert "authorization" in r.headers["access-control-allow-headers"].lower()


def test_CO07_contrato_de_login_estable(env):
    b = env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com", "password": "123456"}).json()
    assert set(b) == {"access_token", "token_type", "user"}
    assert {"idusuarios", "nombrecompleto", "correo", "rol", "esAdmin", "horas_acumuladas",
            "total_certificados", "total_donaciones"} <= set(b["user"])


def test_CO08_ruta_sin_barra_final_no_rompe_clientes(env):
    r = env.client.get("/api/v1/actividades")   # el cliente httpx sigue la redirección 307
    assert r.status_code == 200
