# Informe Técnico Extenso — Unificación Backend FundApp, Evidencias Docker bajo ISO/IEC 25010 y Planes Operativos

**Proyecto:** FundApp API Unificada (Plataforma Web + Aplicación Móvil — Fundación Biosferas)  
**Versión:** 2.0.0  
**Stack:** FastAPI (Python 3.11+ / 3.14), Supabase (PostgreSQL 15+), Docker / Docker Compose, Pytest, OpenAPI 3.1  
**Directorio raíz:** `backend-fundapp-main/`

---

## 1. Contexto Técnico y Alcance de la Unificación

Originalmente existían dos backends independientes (`backend-fundapp-main` para Web y `backend-movilfundapp-main` para Móvil) conectados a la misma instancia de Supabase, con contratos incompatibles en `/api/v1/auth/*`, `/api/v1/actividades/*`, `/api/v1/donaciones/*` y `/api/v1/admin/stats`, además de lógica duplicada, esquemas distintos (`usuarios`/`voluntariado`/`donaciones` vs vistas en `public`) y datos simulados en memoria (`_mock_*`) en el backend móvil.

La solución unificada consolida toda la operación en **una sola API REST** en `/api/v1` dentro de `backend-fundapp-main`, manteniendo separados únicamente los frontends (Web y Móvil):

1. **Capa de Presentación (`app/api/v1/`):** Routers unificados (`auth`, `actividades`, `postulaciones`, `asistencias`, `voluntarios`, `donaciones`, `certificados`, `admin`) + rutas legacy ocultas (`include_in_schema=False`) en `voluntarios.py` para compatibilidad retroactiva sin duplicar Swagger.
2. **Capa de Dominio (`app/domain/schemas/`):** Modelos Pydantic v2 con normalización de alias Web/Móvil (ej. `titulo`/`fecha`/`cupos_totales` → `nombreactividad`/`fechainicio`/`cuposdisponibles`; `creditCard`/`pse`/`nequiDaviplata` → `Tarjeta Crédito`/`PSE`/`Nequi`).
3. **Capa de Servicios (`app/services/`):** Lógica de negocio pura, RBAC por rol y propietario, validación de geofencing Haversine y cálculo real de estadísticas en `/api/v1/auth/me`.
4. **Capa de Infraestructura (`app/infrastructure/`):** Cliente singleton Supabase (`supabase_client.py`) y repositorios por esquema (`usuarios`, `voluntariado`, `donaciones`, `public`), con tolerancia automática en `ActividadRepository` ante columnas opcionales aún no migradas.
5. **Capa Núcleo (`app/core/`):** Configuración central (`config.py`), seguridad dual SHA-256 + bcrypt (`security.py`), dependencias JWT (`dependencies.py`), cálculo geográfico Haversine (`utils.py`) y middleware ASGI puro (`middleware.py`).

---

## 2. Evidencias de Uso de Docker Mapeadas a la Norma ISO/IEC 25010

A continuación se detalla cómo cada artefacto de Docker en este repositorio implementa y permite auditar las características y subcaracterísticas de la norma **ISO/IEC 25010**, junto con las evidencias verificables concretas (archivos, comandos, métricas y registros).

### 2.1 Portabilidad
*Evalúa la capacidad del producto para transferirse de un entorno de hardware/software a otro.*

| Subcaracterística | Implementación concreta en el proyecto | Evidencia verificable (archivos, comandos, salidas/capturas) |
|---|---|---|
| **Adaptabilidad** | `Dockerfile` usa imagen base multiplataforma `python:3.11-slim`; toda configuración depende de variables de entorno en `app/core/config.py` (`Settings`) cargadas con `env_file: .env` en `docker-compose.yml`. `render.yaml` adapta el mismo contenedor a plataforma nube (`runtime: docker`, `$PORT`). | **Archivos:** `Dockerfile`, `docker-compose.yml`, `render.yaml`, `.env.example`, `app/core/config.py`.<br>**Comando:** `docker compose config` (valida resolución de variables sin modificar código). |
| **Instalabilidad** | Instalación determinística en un paso: `COPY requirements.txt .` seguido de `RUN pip install --no-cache-dir -r requirements.txt` dentro de `Dockerfile`. `.dockerignore` excluye `.venv/`, `.env`, `__pycache__/` y `tests/` para builds limpios en cualquier equipo. | **Archivos:** `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `requirements.txt`.<br>**Comandos:** `docker compose up --build -d` o `docker build -t fundapp-api .`<br>**Evidencia:** Log de construcción exitoso (`Successfully built ...`) y ausencia de errores de compilación nativa (la imagen usa Python 3.11, evitando problemas locales de ruedas como `pydantic-core` en Python 3.14 Windows). |
| **Coexistencia y Reemplazabilidad** | El contenedor aísla dependencias de Python 3.11 y librerías del sistema operativo anfitrión, exponiendo únicamente el puerto mapeado `8000:8000` (`fundapp-api`). Puede convivir con otros servicios o reemplazarse por otra réplica idéntica sin afectar el host. | **Archivos:** `docker-compose.yml` (`ports: "8000:8000"`, `container_name: fundapp-api`).<br>**Comandos:** `docker ps --filter "name=fundapp-api"` y `curl http://localhost:8000/openapi.json`. |

### 2.2 Fiabilidad
*Evalúa la capacidad de desempeñar las funciones especificadas bajo condiciones establecidas durante un periodo determinado.*

| Subcaracterística | Implementación concreta en el proyecto | Evidencia verificable |
|---|---|---|
| **Madurez** | Uso de imagen oficial estable `python:3.11-slim`, dependencias versionadas en `requirements.txt` y middleware ASGI puro (`SecurityAndObservabilityMiddleware`) que evita bloqueos conocidos de `BaseHTTPMiddleware` en pruebas y concurrencia. | **Archivos:** `Dockerfile`, `requirements.txt`, `app/core/middleware.py`.<br>**Evidencia:** `pytest -v` → **5 passed in 2.64s** (`tests/test_unified_api.py`). |
| **Disponibilidad** | `Dockerfile` define `HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3` consultando `http://127.0.0.1:8000/health`. Adicionalmente, `/ready` consulta `usuarios.roles` en Supabase para distinguir entre proceso vivo y base de datos disponible (`200` vs `503`). `render.yaml` configura `healthCheckPath: /health`. | **Archivos:** `Dockerfile` (líneas 16-17), `app/main.py` (`/health` y `/ready`), `render.yaml`.<br>**Comandos:** `docker inspect --format='{{json .State.Health}}' fundapp-api`, `curl -i http://localhost:8000/health`, `curl -i http://localhost:8000/ready`.<br>**Evidencia observada en vivo:** `/health` → `200 {"status":"healthy"}`; `/ready` → `200 {"status":"ready","database":"connected"}`. |
| **Tolerancia a fallos** | Manejadores globales en `app/main.py` (`APIError`, `RequestValidationError`, `HTTPException`, `Exception`) y fallback de columnas opcionales en `ActividadRepository` evitan caídas del contenedor ante errores de entrada o esquemas no migrados. | **Archivos:** `app/main.py`, `app/infrastructure/repositories/actividad_repository.py`.<br>**Evidencia observada en vivo:** `POST /api/v1/actividades/` con campos móviles (`titulo`, `fecha`, `cupos_totales`) devolvió `201` incluso antes de ampliar columnas opcionales en `voluntariado.actividades`. |
| **Recuperabilidad** | `docker-compose.yml` configura `restart: unless-stopped` para reinicio automático del contenedor ante caídas del proceso o reinicio del host. En base de datos, `database/001_unify_fundapp_schema.sql` es idempotente y se acompaña de respaldo previo. | **Archivos:** `docker-compose.yml` (línea 10), `database/001_unify_fundapp_schema.sql`.<br>**Comando de prueba de resiliencia:** `docker kill -s SIGTERM fundapp-api` seguido de `docker ps` para evidenciar el reinicio automático y recuperación de estado `healthy`. |

### 2.3 Mantenibilidad
*Evalúa la facilidad con la que el producto puede modificarse, corregirse, mejorarse o probarse.*

| Subcaracterística | Implementación concreta en el proyecto | Evidencia verificable |
|---|---|---|
| **Modularidad** | Separación limpia por capas (`api/v1`, `services`, `infrastructure/repositories`, `domain/schemas`, `core`) empaquetada de forma ordenada (`COPY app ./app`, `COPY database ./database`). | **Archivos:** Estructura completa en `app/` y `Dockerfile`. |
| **Reusabilidad** | Un único `Dockerfile` sirve tanto para desarrollo local (`docker-compose.yml`) como para despliegue continuo en nube (`render.yaml`) y análisis estático (`sonar-project.properties`). | **Archivos:** `Dockerfile`, `docker-compose.yml`, `render.yaml`, `sonar-project.properties`. |
| **Analizabilidad** | `PYTHONUNBUFFERED=1` en `Dockerfile` garantiza salida inmediata de logs hacia `stdout/stderr` para Docker. Cada petición genera `X-Request-ID`, `X-Process-Time-Ms` y línea de log estructurada (`METHOD PATH -> STATUS (ms) [req=...]`). | **Archivos:** `Dockerfile` (líneas 3-4), `app/core/middleware.py`, `app/main.py`.<br>**Comando:** `docker compose logs --tail=50 api`.<br>**Evidencia observada:** Durante pruebas en vivo, el log identificó en segundos un cuello de botella real (`vw_postulaciones` retornando `HTTP/2 522` de Supabase en 24,995 ms), permitiendo corregirlo de inmediato. |
| **Modificabilidad** | Separación total entre código inmutable en imagen y parámetros mutables en `.env` (`CORS_ALLOW_ALL`, `CORS_ORIGINS`, `JWT_EXPIRE_HOURS`, `SUPABASE_URL`), evitando reconstruir la imagen para ajustes de entorno. | **Archivos:** `.env.example`, `docker-compose.yml`, `app/core/config.py`. |
| **Capacidad de ser probado** | Suite automatizada `tests/test_unified_api.py` con dobles en memoria (sin contaminar Supabase) + pruebas en vivo de integración. | **Archivos:** `tests/test_unified_api.py`.<br>**Comando:** `pytest -v` (local o `docker run --rm --env-file .env.example fundapp-api pytest -v` montando `tests/`).<br>**Evidencia:** `5 passed in 2.64s`. |

### 2.4 Eficiencia de Desempeño
*Evalúa el desempeño en relación con la cantidad de recursos utilizados.*

| Subcaracterística | Implementación concreta en el proyecto | Evidencia verificable |
|---|---|---|
| **Comportamiento temporal** | Middleware ASGI puro sin copias intermedias de stream, compresión `GZipMiddleware` (> 1 KB), clientes singleton `@lru_cache` (`supabase_client.py`, `config.py`), y optimización de `/api/v1/admin/stats` consultando solo claves primarias en lugar de `SELECT *` + vistas lentas. | **Evidencia medida en vivo:**<br>- `/api/v1/admin/stats` bajó de **24,995 ms** a **5,077 ms** (80% más rápido).<br>- `/api/v1/voluntarios/`: **649 ms** (28 ítems).<br>- `/api/v1/postulaciones/`: **720 ms** (46 ítems).<br>- `/api/v1/donaciones/`: **599 ms** (56 ítems).<br>- `/api/v1/certificados/`: **875 ms** (31 ítems).<br>- `/api/v1/asistencias/`: **720 ms**.<br>- Cabecera `X-Process-Time-Ms` presente en todas las respuestas. |
| **Utilización de recursos** | Imagen base `python:3.11-slim`, bandera `--no-cache-dir` en `pip` para no almacenar cachés de paquetes dentro de la capa Docker, y `.dockerignore` excluyendo `.venv/` y archivos temporales. | **Archivos:** `Dockerfile`, `.dockerignore`.<br>**Comando:** `docker image ls fundapp-api` y `docker stats --no-stream fundapp-api`. |

### 2.5 Seguridad y Compatibilidad
- **Seguridad (Confidencialidad, Integridad, Trazabilidad):**
  - `.dockerignore` y `.gitignore` impiden que `.env` entre en la imagen Docker o en control de versiones.
  - Cabeceras HTTP defensivas (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` en `/api/v1/auth/*`).
  - `AuthRateLimitMiddleware` protege `/login` y `/register` (30 req/min por IP → `429 RATE_LIMIT_EXCEEDED`).
  - RBAC mediante `AdminUser`, `CurrentUser` y validación estricta de propiedad por usuario; verificación dual de contraseñas (`bcrypt` + `SHA-256` con `hmac.compare_digest`).
  - **Evidencia verificable:** `test_health_and_security_headers` y `test_password_verification_supports_sha256_and_bcrypt` en `pytest -v`.
- **Compatibilidad (Interoperabilidad / Coexistencia):**
  - Contrato unificado OpenAPI 3.1 en `/openapi.json`, `/docs` y `/redoc`.
  - Soporte simultáneo de payloads Web y Móvil en creación de actividades y métodos de pago en donaciones.
  - **Nota sobre entorno Docker local durante esta sesión:** Al verificar `docker info` en el equipo actual, el demonio `dockerDesktopLinuxEngine` no se encontraba iniciado; por ello la validación de ejecución en vivo se efectuó sobre el entorno virtual Python local (`.venv`) contra Supabase real, dejando listos los comandos de captura Docker para ejecutarlos apenas se inicie Docker Desktop.

---

## 3. Análisis y Desarrollo de los Planes del Proyecto

### 3.1 Plan de Calidad del Software (ISO/IEC 25010 + SonarQube)
- **Objetivo:** Garantizar que la unificación Web + Móvil cumpla estándares verificables de seguridad, fiabilidad, mantenibilidad y compatibilidad.
- **Controles implementados:**
  1. Arquitectura en 5 capas sin lógica de negocio en routers ni fallbacks simulados en producción.
  2. Trazabilidad (`X-Request-ID`) y medición de latencia (`X-Process-Time-Ms`) en el 100% de las peticiones.
  3. Validación automática de contratos con Pydantic v2 y respuestas uniformes de error (`detail`, `error_code`, `request_id`).
  4. Configuración de análisis estático en `sonar-project.properties` (`sonar.sources=app`, `sonar.tests=tests`, exclusión de `.venv` y artefactos generados).
- **Criterio de aceptación (Quality Gate):** 0 pruebas fallidas en `pytest -v`, `/ready` en `200`, 0 secretos en el repositorio/imagen, y en SonarQube Rating A en Bugs/Vulnerabilities/Code Smells y < 3% duplicación (a registrar tras correr `sonar-scanner`).

### 3.2 Plan de Instalación y Despliegue (Local, Docker y Nube)
- **Objetivo:** Permitir el levantamiento reproducible del backend en cualquier computador o servidor en menos de 5 minutos.
- **Prerrequisitos:** Docker Desktop (o Python 3.11+), credenciales de Supabase (`SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_KEY`) y `JWT_SECRET`.
- **Fases de ejecución:**
  1. Descomprimir paquete / clonar repositorio.
  2. Crear `.env` desde `.env.example` y asignar credenciales.
  3. Ejecutar migración SQL `database/001_unify_fundapp_schema.sql` en Supabase SQL Editor.
  4. Construir y levantar contenedor: `docker compose up --build -d`.
  5. Validar endpoints `/health`, `/ready` y `/docs`.
- **Despliegue en nube (Render):** Conectar repositorio con `render.yaml` (`runtime: docker`, `healthCheckPath: /health`), configurar variables `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_KEY` y `CORS_ALLOW_ALL=true`.

### 3.3 Plan de Pruebas (Unitarias, Integración y Smoke Tests Web/Móvil)
- **Nivel 1 — Pruebas Unitarias y de Contrato (`tests/test_unified_api.py`):**
  - Valida `/health`, cabeceras de seguridad, presencia de todos los endpoints Web y Móvil en `/openapi.json`, hashing dual SHA-256/bcrypt, distancia Haversine/geofencing y flujo completo autenticado con repositorios falsos en memoria.
  - **Resultado verificado:** `5 passed in 2.64s`.
- **Nivel 2 — Pruebas de Integración en Vivo contra Supabase:**
  - *Lectura Web/Móvil:* `GET /api/v1/actividades/` (`200`, 31 registros), `GET /api/v1/actividades/?q=a` (`200`, 31 registros), `GET /api/v1/voluntarios/` (`200`, 28 registros), `GET /api/v1/postulaciones/` (`200`, 46 registros), `GET /api/v1/donaciones/` (`200`, 56 registros), `GET /api/v1/certificados/` (`200`, 31 registros), `GET /api/v1/asistencias/` (`200`, 0 registros), `GET /api/v1/admin/stats` (`200`, 70 usuarios, 31 actividades, 28 voluntarios, 46 postulaciones, 56 donaciones).
  - *Escritura y limpieza (Actividad desde Web y Móvil):* `POST /api/v1/actividades/` con payload Web (`nombreactividad`, `fechainicio`) → `201` (ID 46) → lectura `GET /46` (`200`) → eliminación `DELETE /46` (`200`). `POST /api/v1/actividades/` con payload Móvil (`titulo`, `fecha`, `cupos_totales`) → `201` (ID 47) → eliminación `DELETE /47` (`200`).
- **Nivel 3 — Pendiente tras ejecutar migración SQL en Supabase:**
  - Probar `POST /api/v1/asistencias/` (check-in GPS) y `PATCH /api/v1/asistencias/{id}` (check-out podómetro) en vivo una vez ejecutado `database/001_unify_fundapp_schema.sql` en Supabase.

### 3.4 Plan de Respaldo, Migración y Contingencia / Recuperación
- **Respaldo (Backup):**
  - *Antes de cambios:* Respaldo lógico con `pg_dump -Fc` de los esquemas `usuarios`, `voluntariado`, `donaciones` y `public`, o snapshot manual en el panel de Supabase; conservación del esquema histórico `respaldo_20261124`.
  - *Frecuencia recomendada:* Respaldo diario automático en Supabase + respaldo manual previo a cada migración SQL.
- **Migración:**
  - Ejecución de `database/001_unify_fundapp_schema.sql` en Supabase SQL Editor. Agrega columnas enteras (`usuarios_idusuarios`, `actividades_idactividades`, `postulaciones_idpostulaciones`, `foto_evidencia_url`) a `public.asistencias` sin borrar registros previos y añade campos opcionales de geolocalización a `voluntariado.actividades`.
- **Contingencia y Recuperación ante Fallos:**
  - *Escenario A — Caída del contenedor API:* `restart: unless-stopped` reinicia automáticamente; si persiste, `docker compose logs --tail=100 api` para diagnosticar por `X-Request-ID`.
  - *Escenario B — Degradación o falla de vista SQL en Supabase (ej. `vw_postulaciones` 522):* Los repositorios críticos consultan directamente las tablas base (`voluntariado.postulaciones`, `voluntariado.actividades`) y `/ready` reporta `503 degraded` para alertas tempranas.
  - *Escenario C — Error en despliegue de nueva versión:* Rollback inmediato reconstruyendo imagen desde commit anterior o restaurando dump de BD si hubo cambios de esquema.
  - *Escenario D — Fuga o rotación de secretos:* Regenerar `JWT_SECRET` o `SUPABASE_SERVICE_KEY` en `.env` y reiniciar contenedor (`docker compose up -d --force-recreate`).

### 3.5 Plan de Capacitación
- **Frontend Web y Móvil (90 min):** Consumo de contrato unificado `/api/v1`, uso de `access_token`, filtros en `/actividades/`, check-in/check-out GPS en `/asistencias/`, normalización de pagos y lectura de errores (`error_code`, `request_id`).
- **Administración (60 min):** Uso de Swagger (`/docs`), autenticación Bearer, creación/edición de actividades, cambio de estado de postulaciones, emisión de certificados y consulta de `/admin/stats`.
- **Operación y Soporte (60 min):** Operación de Docker (`up`, `down`, `logs`, `inspect`), verificación `/health` y `/ready`, seguimiento de incidencias por `X-Request-ID`, respaldos y ejecución de `sonar-scanner`.

---

## 4. Riesgos Identificados y Mitigaciones

| Riesgo | Impacto | Mitigación aplicada / recomendada |
|---|---|---|
| No haber ejecutado `database/001_unify_fundapp_schema.sql` en Supabase | Falla al registrar check-in/check-out GPS en `public.asistencias` (incompatibilidad `uuid` vs `integer`) | Ejecutar el script SQL idempotente en Supabase SQL Editor antes de habilitar asistencias GPS en producción. |
| Vista `vw_postulaciones` en Supabase con timeout `522` | Lentitud > 20s en `/postulaciones/` y `/admin/stats` | Se eliminó la consulta obligatoria a `vw_postulaciones` en el camino crítico (latencia actual ~720 ms); revisar índices/definición de esa vista en Supabase. |
| Exposición de `.env` o `SUPABASE_SERVICE_KEY` en ZIP/Git | Riesgo crítico de seguridad | `.env` excluido en `.gitignore`, `.dockerignore` y del paquete `.zip` portable; el usuario debe copiar `.env.example` → `.env` en la máquina destino. |
| Diferencia de `JWT_SECRET` entre sesiones previas | Tokens antiguos emitidos antes de la unificación invalidan con `401` | Configurar en `.env` el mismo `JWT_SECRET` original de producción si existen sesiones activas previas. |

---

## 5. Comandos Clave de Operación y Verificación

```powershell
# 1. Validar configuración Docker Compose
docker compose config

# 2. Construir imagen y levantar API en segundo plano
docker compose up --build -d

# 3. Ver estado de salud (HEALTHCHECK) y logs
docker ps
docker inspect --format='{{json .State.Health}}' fundapp-api
docker compose logs -f api

# 4. Probar endpoints de salud y documentación
curl http://localhost:8000/health
curl http://localhost:8000/ready
# Abrir en navegador: http://localhost:8000/docs

# 5. Ejecutar pruebas automatizadas (local con venv)
.\.venv\Scripts\python.exe -m pytest -v

# 6. Ejecutar análisis SonarQube (requiere servidor SonarQube activo)
sonar-scanner -Dsonar.host.url=http://TU_SONAR:9000 -Dsonar.token=TU_TOKEN
```
