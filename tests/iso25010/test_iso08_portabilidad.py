"""ISO/IEC 25010 · Portabilidad (adaptabilidad, instalabilidad, reemplazabilidad) — verificación de artefactos Docker/entorno."""
import re

from helpers import ROOT, defect


def _t(nombre):
    return (ROOT / nombre).read_text(encoding="utf-8")


def test_PO01_dockerfile_imagen_base_y_arranque():
    d = _t("Dockerfile")
    assert re.search(r"^FROM python:3\.11-slim", d, re.M)
    assert "EXPOSE 8000" in d and "uvicorn" in d and "app.main:app" in d


def test_PO02_dockerfile_instalacion_determinista_y_sin_cache():
    d = _t("Dockerfile")
    assert d.index("COPY requirements.txt") < d.index("pip install") < d.index("COPY app")  # capas cacheables
    assert "--no-cache-dir" in d


def test_PO03_healthcheck_declarado():
    assert "HEALTHCHECK" in _t("Dockerfile") and "/health" in _t("Dockerfile")


def test_PO04_sin_secretos_en_la_imagen():
    d = _t("Dockerfile")
    assert not re.search(r"^ENV .*(KEY|SECRET|PASSWORD|TOKEN)", d, re.M | re.I)
    assert "COPY .env" not in d


def test_PO05_dockerignore_excluye_secretos_y_ruido():
    ig = _t(".dockerignore").splitlines()
    for esperado in (".env", ".git/", "__pycache__/", "tests/"):
        assert esperado in ig, esperado


def test_PO06_compose_externaliza_configuracion_y_se_recupera():
    c = _t("docker-compose.yml")
    assert "env_file" in c and ".env" in c and "8000:8000" in c and "restart: unless-stopped" in c


def test_PO07_env_example_cubre_toda_la_configuracion_requerida():
    ejemplo = _t(".env.example")
    for var in ("SUPABASE_URL", "SUPABASE_KEY", "SUPABASE_SERVICE_KEY", "JWT_SECRET"):
        assert re.search(rf"^{var}=", ejemplo, re.M), var
    assert not re.search(r"eyJ[A-Za-z0-9_-]{20,}", ejemplo)   # ningún JWT real pegado


def test_PO08_gitignore_protege_env():
    assert ".env" in _t(".gitignore").splitlines()


def test_PO09_dependencias_con_version_acotada():
    for linea in _t("requirements.txt").splitlines():
        if linea.strip() and not linea.startswith("#"):
            assert re.search(r"==|<", linea), f"sin límite de versión: {linea}"


def test_PO10_despliegue_en_nube_declara_healthcheck():
    assert "/health" in _t("render.yaml")


def test_PO11_script_sql_de_migracion_es_idempotente():
    sql = _t("database/001_unify_fundapp_schema.sql").upper()
    assert "IF NOT EXISTS" in sql
    assert "DROP TABLE" not in sql and "TRUNCATE" not in sql


@defect("D-28 El contenedor se ejecuta como root (falta instrucción USER)", "Media")
def test_POD28_contenedor_sin_privilegios_de_root():
    assert re.search(r"^USER\s+(?!root)", _t("Dockerfile"), re.M)


@defect("D-29 pytest se instala en la imagen de producción (falta requirements-dev separado)", "Baja")
def test_POD29_dependencias_de_prueba_fuera_de_produccion():
    assert "pytest" not in _t("requirements.txt").lower()


@defect("D-30 uvicorn sin --proxy-headers: tras Render/Nginx todos los clientes comparten IP (rate-limit y logs imprecisos)", "Media")
def test_POD30_uvicorn_confia_en_cabeceras_de_proxy():
    assert "--proxy-headers" in _t("Dockerfile")
