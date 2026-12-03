"""ISO/IEC 25010 · Eficiencia de Desempeño (comportamiento temporal, utilización de recursos, capacidad).
Umbrales configurables por variables de entorno (por defecto, conservadores para CI)."""
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.core.utils import calculate_haversine_distance
from app.main import app
from helpers import APP, defect

P95_MS = float(os.getenv("FUNDAPP_P95_MS", "100"))
LIST_MS = float(os.getenv("FUNDAPP_LIST_MS", "1500"))


def _p95(values):
    s = sorted(values)
    return s[int(0.95 * (len(s) - 1))]


def test_EF01_latencia_health_p95(env):
    tiempos = []
    for _ in range(200):
        t = time.perf_counter()
        assert env.client.get("/health").status_code == 200
        tiempos.append((time.perf_counter() - t) * 1000)
    print(f"\n[EF01] /health n=200 media={statistics.mean(tiempos):.2f}ms p95={_p95(tiempos):.2f}ms")
    assert _p95(tiempos) < P95_MS


def test_EF02_cabecera_x_process_time_es_numerica(env):
    v = env.client.get("/health").headers["X-Process-Time-Ms"]
    assert float(v) >= 0


def test_EF03_listado_grande_responde_rapido_y_comprime(env):
    env.repos.actividad.items = [
        {"idactividades": i, "nombreactividad": f"Actividad {i}", "descripcion": "Texto largo " * 20,
         "fechainicio": "2026-10-15", "cuposdisponibles": 10, "latitud": 4.7, "longitud": -74.0,
         "radio_permitido_metros": 100, "categoria": "General"} for i in range(2000)
    ]
    t = time.perf_counter()
    r = env.client.get("/api/v1/actividades/")
    ms = (time.perf_counter() - t) * 1000
    print(f"\n[EF03] 2000 actividades: {ms:.0f}ms, content-encoding={r.headers.get('content-encoding')}")
    assert r.status_code == 200 and len(r.json()) == 2000
    assert r.headers.get("content-encoding") == "gzip"
    assert ms < LIST_MS


def test_EF04_concurrencia_10_hilos_x_20_peticiones():
    def worker(_):
        c = TestClient(app)
        return [c.get("/health").status_code for _ in range(20)]

    t = time.perf_counter()
    with ThreadPoolExecutor(max_workers=10) as ex:
        codigos = [c for lote in ex.map(worker, range(10)) for c in lote]
    seg = time.perf_counter() - t
    print(f"\n[EF04] {len(codigos)} peticiones concurrentes en {seg:.2f}s ({len(codigos)/seg:.0f} req/s)")
    assert len(codigos) == 200 and set(codigos) == {200}


def test_EF05_haversine_100k_calculos_menos_de_1s():
    t = time.perf_counter()
    for i in range(100_000):
        calculate_haversine_distance(4.711, -74.0721, 4.711 + i * 1e-7, -74.0721)
    assert time.perf_counter() - t < 1.0


@defect("D-07 Listados sin paginación (se devuelve toda la tabla)", "Media")
def test_EFD07_listados_soportan_paginacion(env):
    params = {p["name"] for p in env.client.get("/openapi.json").json()["paths"]["/api/v1/actividades/"]["get"].get("parameters", [])}
    assert params & {"limit", "page", "offset", "skip"}


@defect("D-08 /admin/stats descarga todas las filas para contarlas (24 995 ms → 5 077 ms medidos)", "Media")
def test_EFD08_stats_usa_conteo_en_base_de_datos():
    assert 'count="exact"' in (APP / "api" / "v1" / "admin.py").read_text(encoding="utf-8")


@defect("D-09 Filtros de actividades se hacen en Python tras traer toda la tabla", "Baja")
def test_EFD09_filtrado_delegado_a_la_base_de_datos():
    src = (APP / "infrastructure" / "repositories" / "actividad_repository.py").read_text(encoding="utf-8")
    assert "ilike" in src or ".or_(" in src
