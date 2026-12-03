"""ISO/IEC 25010 · Usabilidad / capacidad de interacción (reconocibilidad, protección contra errores, mensajes)."""
import pytest

from helpers import defect


def test_US01_contrato_de_error_uniforme(env):
    casos = [
        (env.client.get("/api/v1/auth/me"), 401),
        (env.client.get("/api/v1/voluntarios/", headers=env.vol()), 403),
        (env.client.get("/api/v1/actividades/9999"), 404),
        (env.client.post("/api/v1/auth/register", json={"nombrecompleto": "X", "numerodocumento": "1020304050",
                                                       "email": "n@correo.com", "password": "abc12345"}), 409),
        (env.client.post("/api/v1/auth/login", json={"email": "no-es-correo", "password": "x"}), 422),
    ]
    for resp, esperado in casos:
        assert resp.status_code == esperado
        body = resp.json()
        assert {"detail", "error_code", "request_id"} <= set(body), body
        assert body["error_code"] == ("VALIDATION_ERROR" if esperado == 422 else f"HTTP_{esperado}")


def test_US02_422_indica_que_campo_fallo(env):
    r = env.client.post("/api/v1/auth/register", json={"nombrecompleto": "Ana", "numerodocumento": "123", "email": "a@b.co"})
    campos = [e["campo"] for e in r.json()["errors"]]
    assert "password" in campos
    assert r.json()["detail"].startswith("Datos de entrada inválidos")


def test_US03_mensajes_de_negocio_en_espanol(env):
    assert env.client.get("/api/v1/auth/me").json()["detail"] == "Token requerido"
    assert "administrador" in env.client.get("/api/v1/voluntarios/", headers=env.vol()).json()["detail"]
    assert "no encontrada" in env.client.get("/api/v1/actividades/9999").json()["detail"].lower()


def test_US04_www_authenticate_en_401(env):
    assert env.client.get("/api/v1/auth/me").headers.get("www-authenticate") == "Bearer"


def test_US05_documentacion_interactiva_disponible(env):
    for ruta in ("/docs", "/redoc"):
        r = env.client.get(ruta)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    spec = env.client.get("/openapi.json").json()
    assert "BearerAuth" in spec["components"]["securitySchemes"]
    assert len(spec.get("tags", [])) >= 8


def test_US06_toda_operacion_tiene_resumen_y_etiqueta(env):
    for path, ops in env.client.get("/openapi.json").json()["paths"].items():
        for metodo, op in ops.items():
            assert op.get("summary") and op.get("tags"), f"{metodo.upper()} {path}"


@defect("D-10 Mensajes de validación de Pydantic quedan en inglés ('Field required')", "Baja")
def test_USD10_mensajes_422_en_espanol(env):
    r = env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com"})
    assert all("field required" not in e["mensaje"].lower() for e in r.json()["errors"])


@defect("D-21 404/405 de rutas inexistentes no usan el contrato de error propio (sin error_code ni request_id)", "Baja")
def test_USD21_404_de_ruta_inexistente_sigue_el_contrato(env):
    body = env.client.get("/api/v1/no-existe").json()
    assert {"detail", "error_code", "request_id"} <= set(body)
