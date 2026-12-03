"""ISO/IEC 25010 · Mantenibilidad (modularidad, reusabilidad, analizabilidad, modificabilidad, capacidad de prueba).
Pruebas estáticas sobre el código fuente con `ast` (sin dependencias externas)."""
import ast
import re

from helpers import APP, ROOT, complexity, defect, functions, py_files

MAX_CC = 10
MAX_LINEAS = 50
MIN_DOCSTRING_PCT = 60


def _imports(path):
    mods = []
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.ImportFrom) and n.module:
            mods.append(n.module)
        elif isinstance(n, ast.Import):
            mods += [a.name for a in n.names]
    return mods


def test_MA01_todo_el_codigo_es_sintacticamente_valido():
    for f in py_files():
        ast.parse(f.read_text(encoding="utf-8"))


def test_MA02_capas_internas_sin_dependencias_ascendentes():
    reglas = {"domain": ("app.infrastructure", "app.services", "app.api"),
              "infrastructure": ("app.services", "app.api"),
              "services": ("app.api",),
              "core": ("app.services", "app.api", "app.infrastructure")}
    for capa, prohibidos in reglas.items():
        for f in py_files(APP / capa):
            malos = [m for m in _imports(f) if m.startswith(prohibidos)]
            assert not malos, f"{f.relative_to(ROOT)} importa {malos}"


def test_MA03_sin_print_ni_marcas_pendientes():
    for f in py_files():
        src = f.read_text(encoding="utf-8")
        assert not re.search(r"\bprint\(", src), f
        assert not re.search(r"\b(TODO|FIXME)\b", src), f


@defect("D-22 Funciones con complejidad ciclomática > 10 (_friendly_database_error=21, ActividadService.get_all=14)", "Media")
def test_MAD22_complejidad_ciclomatica_maxima():
    malas = [f"{p.relative_to(ROOT)}:{fn.name}={complexity(fn)}" for p in py_files() for fn in functions(p) if complexity(fn) > MAX_CC]
    assert not malas, malas


@defect("D-23 Funciones de más de 50 líneas (AsistenciaService.check_in, AuthService.register)", "Baja")
def test_MAD23_longitud_maxima_de_funcion():
    malas = [f"{p.relative_to(ROOT)}:{fn.name}" for p in py_files() for fn in functions(p) if fn.end_lineno - fn.lineno + 1 > MAX_LINEAS]
    assert not malas, malas


@defect("D-24 Solo ~14 % de las funciones públicas tiene docstring (meta ≥ 60 %)", "Baja")
def test_MAD24_cobertura_de_docstrings():
    pub = [fn for p in py_files() for fn in functions(p) if not fn.name.startswith("_")]
    pct = 100 * sum(ast.get_docstring(fn) is not None for fn in pub) / len(pub)
    assert pct >= MIN_DOCSTRING_PCT, f"{pct:.1f}%"


@defect("D-11b 4 bloques 'except Exception: pass' silenciosos", "Media")
def test_MAD11b_sin_excepciones_silenciadas():
    malos = []
    for p in py_files():
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.ExceptHandler) and len(n.body) == 1 and isinstance(n.body[0], ast.Pass):
                malos.append(f"{p.relative_to(ROOT)}:{n.lineno}")
    assert not malos, malos


@defect("D-25 La capa API accede a infraestructura (repos/Supabase) en vez de solo a servicios; admin.py ejecuta consultas directas", "Media")
def test_MAD25_routers_no_dependen_de_infraestructura():
    malos = [f"{p.relative_to(ROOT)}" for p in py_files(APP / "api") if any(m.startswith("app.infrastructure") for m in _imports(p))]
    assert not malos, malos


@defect("D-26 Función _service() duplicada en 7 routers (falta inyección de dependencias con Depends)", "Baja")
def test_MAD26_sin_duplicacion_de_fabricas_de_servicio():
    dup = [p.name for p in (APP / "api" / "v1").glob("*.py") if "def _service" in p.read_text(encoding="utf-8")]
    assert len(dup) <= 1, dup


@defect("D-27 Repositorios (capa de datos) sin pruebas directas: solo se ejercitan mediante fakes", "Media")
def test_MAD27_existen_pruebas_para_cada_router_y_servicio():
    texto = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").rglob("test_*.py"))
    faltan = [p.stem for p in (APP / "infrastructure" / "repositories").glob("*_repository.py") if p.stem not in texto]
    assert not faltan, f"Repositorios sin pruebas directas: {faltan}"
