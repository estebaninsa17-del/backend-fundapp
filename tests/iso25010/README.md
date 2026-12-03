# Suite de calidad ISO/IEC 25010 · FundApp API

Copia estas carpetas/archivos en la raíz del backend (`fundapp-backend-unificado/`):

    pytest.ini · requirements-dev.txt · tools/ · tests/iso25010/

Ejecutar (Windows PowerShell o Linux/Mac, con el entorno virtual activo):

    pip install -r requirements-dev.txt
    python tools/run_quality_suite.py          # todo + reports/resumen_iso25010.md
    python -m pytest tests/iso25010 -v         # solo las pruebas

No requiere Supabase ni Docker: usa repositorios en memoria (tests/iso25010/fakes.py).

## Convención
- Prueba normal que pasa  → requisito cumplido.
- Prueba normal que falla → regresión / defecto nuevo.
- `@defect(...)` (aparece como XFAIL) → DEFECTO CONFIRMADO: la prueba describe el comportamiento correcto.
  Al corregir el defecto aparecerá XPASS: quita el marcador `@defect` de esa prueba.

## Archivos por característica
| Archivo | Característica |
|---|---|
| test_iso01_adecuacion_funcional.py | Adecuación Funcional |
| test_iso02_eficiencia.py | Eficiencia de Desempeño (umbrales: FUNDAPP_P95_MS, FUNDAPP_LIST_MS) |
| test_iso03_compatibilidad.py | Compatibilidad |
| test_iso04_usabilidad.py | Usabilidad |
| test_iso05_fiabilidad.py | Fiabilidad |
| test_iso06_seguridad.py | Seguridad |
| test_iso07_mantenibilidad.py | Mantenibilidad (análisis estático con ast) |
| test_iso08_portabilidad.py | Portabilidad (artefactos Docker/entorno) |
