# FundApp — Backend API Unificado (Web + Móvil)

API REST unificada desarrollada con **FastAPI + Supabase (PostgreSQL)** bajo arquitectura limpia, contenerización **Docker** y lineamientos de calidad **ISO/IEC 25010**, diseñada para servir tanto a la **plataforma Web** como a la **aplicación Móvil** desde un único repositorio y una sola base de datos.

---

## Estructura del proyecto

```text
backend-fundapp-main/
├── app/
│   ├── api/v1/                 # Capa HTTP / Routers unificados (/api/v1)
│   │   ├── auth.py             # Login, registro, perfil (/me)
│   │   ├── actividades.py      # CRUD y búsqueda/filtros de actividades
│   │   ├── postulaciones.py    # Postulaciones de voluntarios y estados
│   │   ├── asistencias.py      # Check-in GPS (Haversine) y check-out (podómetro)
│   │   ├── voluntarios.py      # Listado de voluntarios (+ compatibilidad legacy)
│   │   ├── donaciones.py       # Registro y consulta de donaciones
│   │   ├── certificados.py     # Emisión, consulta y validación pública
│   │   ├── admin.py            # Métricas y reportes administrativos
│   │   └── router.py
│   ├── core/                   # Configuración, seguridad, dependencias, middleware, GPS
│   ├── domain/schemas/         # DTOs y modelos Pydantic
│   ├── infrastructure/         # Cliente Supabase y repositorios por tabla/esquema
│   ├── services/               # Lógica de negocio y reglas RBAC
│   └── main.py                 # Entry point, CORS, manejadores de error y healthchecks
├── database/
│   └── 001_unify_fundapp_schema.sql  # Migración SQL idempotente para Supabase
├── docs/
│   └── ISO_25010.md            # Matriz de cumplimiento ISO/IEC 25010
├── tests/
│   └── test_unified_api.py     # Pruebas automatizadas con pytest
├── Dockerfile
├── docker-compose.yml
├── render.yaml
├── .env.example
└── requirements.txt
```

---

## 1. Migración de Base de Datos (Supabase)

Antes de usar el módulo de **Asistencias GPS** o coordenadas por actividad en Supabase real, ejecuta el script idempotente [database/001_unify_fundapp_schema.sql](database/001_unify_fundapp_schema.sql) en **Supabase → SQL Editor**. Esto enlaza `public.asistencias` con `usuarios.usuarios(idusuarios)` y `voluntariado.actividades(idactividades)` sin perder ningún dato existente.

---

## 2. Configuración del archivo `.env`

Crea tu `.env` a partir de la plantilla:

```bash
cp .env.example .env
```

Variables requeridas:

```env
SUPABASE_URL=https://tu-proyecto.supabase.co
SUPABASE_KEY=tu-supabase-anon-key
SUPABASE_SERVICE_KEY=tu-supabase-service-role-key
JWT_SECRET=tu-jwt-secret
```

---

## 3. Ejecución con Docker (Recomendado)

```bash
docker compose up --build
```

O manualmente con Docker:

```bash
docker build -t fundapp-api .
docker run -d --name fundapp-api -p 8000:8000 --env-file .env fundapp-api
```

---

## 4. Ejecución local sin Docker

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

---

## Documentación Interactiva

- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`
- **OpenAPI JSON:** `http://localhost:8000/openapi.json`
- **Liveness / Readiness:** `http://localhost:8000/health` y `http://localhost:8000/ready`

---

## Endpoints Unificados (`/api/v1`)

| Módulo | Método | Ruta | Auth | Uso principal |
|---|---|---|---|---|
| **Auth** | `POST` | `/api/v1/auth/login` | Pública | Web y Móvil (SHA-256 / bcrypt) |
| **Auth** | `POST` | `/api/v1/auth/register` | Pública | Web y Móvil |
| **Auth** | `GET` | `/api/v1/auth/me` | JWT | Perfil + métricas reales |
| **Auth** | `PATCH` | `/api/v1/auth/me` | JWT | Actualizar perfil |
| **Actividades** | `GET` | `/api/v1/actividades/` | Pública | Listar / buscar (`?q=&categoria=`) |
| **Actividades** | `GET` | `/api/v1/actividades/{idactividades}` | Pública | Detalle de actividad |
| **Actividades** | `POST` / `PATCH` / `DELETE` | `/api/v1/actividades/...` | Admin | Gestión de actividades |
| **Postulaciones** | `GET` | `/api/v1/postulaciones/` | JWT | Mis postulaciones (Admin: todas) |
| **Postulaciones** | `GET` | `/api/v1/postulaciones/usuario/{idusuarios}` | JWT | Por usuario (con RBAC) |
| **Postulaciones** | `POST` | `/api/v1/postulaciones/` | JWT | Postularse a actividad |
| **Postulaciones** | `PATCH` | `/api/v1/postulaciones/{idpostulaciones}/estado` | Admin | Aprobar / rechazar / completar |
| **Asistencias GPS** | `GET` | `/api/v1/asistencias/` | JWT | Listar asistencias GPS |
| **Asistencias GPS** | `POST` | `/api/v1/asistencias/` | JWT | Check-in GPS (Haversine) — Móvil |
| **Asistencias GPS** | `PATCH` | `/api/v1/asistencias/{asistencia_id}` | JWT | Check-out podómetro — Móvil |
| **Voluntarios** | `GET` | `/api/v1/voluntarios/` | Admin | Listar voluntarios |
| **Donaciones** | `GET` | `/api/v1/donaciones/` | JWT | Mis donaciones (Admin: todas) |
| **Donaciones** | `POST` | `/api/v1/donaciones/` | Opcional | Donar (autenticado o invitado) |
| **Certificados** | `GET` | `/api/v1/certificados/` | JWT | Listar certificados |
| **Certificados** | `GET` | `/api/v1/certificados/voluntariado` | JWT | Mis certificados de voluntariado |
| **Certificados** | `GET` | `/api/v1/certificados/donaciones` | JWT | Mis certificados de donaciones |
| **Certificados** | `GET` | `/api/v1/certificados/usuario/{idusuarios}` | JWT | Certificados por usuario |
| **Certificados** | `POST` | `/api/v1/certificados/` | Admin | Emitir certificado |
| **Certificados** | `POST` | `/api/v1/certificados/validar` | Pública | Validar por documento |
| **Admin** | `GET` | `/api/v1/admin/stats` | Admin | Métricas globales del sistema |
| **Admin** | `GET` | `/api/v1/admin/asistencias` | Admin | Todas las asistencias GPS |
| **Admin** | `GET` | `/api/v1/admin/postulaciones` | Admin | Todas las postulaciones |

---

## Pruebas Automatizadas

```bash
pytest -v
```

---

## Levantar el proyecto desde cero en otro computador (Paquete Portable)

1. Descomprime el archivo `.zip` en una carpeta (por ejemplo `C:\fundapp-backend` o `~/fundapp-backend`).
2. Entra a la carpeta descomprimida y crea tu archivo `.env` a partir de la plantilla (por seguridad el `.zip` **no** incluye credenciales reales):
   ```bash
   cp .env.example .env
   ```
   Edita `.env` y coloca `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_KEY` y `JWT_SECRET`.
3. Si aún no se ha aplicado en tu base de datos Supabase, ejecuta [database/001_unify_fundapp_schema.sql](database/001_unify_fundapp_schema.sql) en **Supabase → SQL Editor**.
4. **Con Docker Desktop abierto (opción recomendada):**
   ```bash
   docker compose up --build -d
   ```
   O **sin Docker (Python 3.11+):**
   ```bash
   python -m venv .venv
   # Windows: .\.venv\Scripts\Activate.ps1
   # Linux/Mac: source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
5. Verifica en el navegador o terminal:
   - `http://localhost:8000/health` → `{"status":"healthy"}`
   - `http://localhost:8000/ready` → `{"status":"ready","database":"connected"}`
   - `http://localhost:8000/docs` → Swagger UI unificado (Web + Móvil)

---

## Documentación y Anexos Adicionales

- **Informe extenso (Docker + ISO/IEC 25010 + Planes):** [docs/INFORME_TECNICO_DOCKER_ISO25010_PLANES.md](docs/INFORME_TECNICO_DOCKER_ISO25010_PLANES.md) y [docs/Informe_Tecnico_Extenso_FundApp.pdf](docs/Informe_Tecnico_Extenso_FundApp.pdf)
- **Manual y anexos en PDF:** [docs/Documentacion_Tecnica_Completa_FundApp.pdf](docs/Documentacion_Tecnica_Completa_FundApp.pdf)
- **Matriz ISO/IEC 25010:** [docs/ISO_25010.md](docs/ISO_25010.md)
- **Anexo Excel (inventario de endpoints):** [docs/anexo_excel_inventario_fundapp.csv](docs/anexo_excel_inventario_fundapp.csv)
- **Configuración SonarQube:** [sonar-project.properties](sonar-project.properties)

