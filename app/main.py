import logging
import traceback

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from postgrest.exceptions import APIError

from app.api.v1.router import router
from app.core.config import get_settings
from app.core.middleware import (
    AuthRateLimitMiddleware,
    SecurityAndObservabilityMiddleware,
)
from app.infrastructure.supabase_client import get_supabase_admin

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("fundapp.main")

settings = get_settings()

TAGS_METADATA = [
    {
        "name": "Autenticación",
        "description": "Inicio de sesión, registro y perfil unificado para Web y Móvil.",
    },
    {
        "name": "Actividades",
        "description": "Consulta, búsqueda y administración de actividades de voluntariado.",
    },
    {
        "name": "Postulaciones",
        "description": "Inscripción de voluntarios a actividades y gestión de estados.",
    },
    {
        "name": "Asistencias GPS",
        "description": "Check-in con geofencing Haversine y check-out con podómetro (Móvil).",
    },
    {
        "name": "Voluntarios",
        "description": "Listado y administración de voluntarios registrados.",
    },
    {
        "name": "Donaciones",
        "description": "Registro y consulta de donaciones (Web, Móvil e invitados).",
    },
    {
        "name": "Certificados",
        "description": "Emisión, consulta y validación pública de certificados.",
    },
    {
        "name": "Administración",
        "description": "Métricas consolidadas y reportes globales para administradores.",
    },
    {
        "name": "Health",
        "description": "Estado del servicio y verificación de disponibilidad (ISO/IEC 25010).",
    },
]

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "API REST unificada de FundApp (Fundación Biosferas) para la plataforma Web y la App Móvil.\n\n"
        "Diseñada bajo arquitectura limpia por capas, Docker y criterios de calidad **ISO/IEC 25010**."
    ),
    openapi_tags=TAGS_METADATA,
    swagger_ui_parameters={"persistAuthorization": True},
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(AuthRateLimitMiddleware, max_requests=30, window_seconds=60)
app.add_middleware(SecurityAndObservabilityMiddleware)
cors_origins = settings.get_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=("*" not in cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)


def _friendly_database_error(exc: APIError) -> tuple[int, str, str]:
    code = getattr(exc, "code", None)
    message = (getattr(exc, "message", None) or str(exc) or "").lower()
    details = (getattr(exc, "details", None) or "").lower()
    hint = (getattr(exc, "hint", None) or "").lower()
    error_text = " ".join([message, details, hint])

    if code == "23505" or "duplicate key" in error_text or "unique constraint" in error_text:
        if "numerodocumento" in error_text or "documento" in error_text:
            return 409, "Este número de documento ya está registrado.", "DUPLICATE_DOCUMENT"
        if "correo" in error_text or "email" in error_text:
            return 409, "Este correo electrónico ya está registrado.", "DUPLICATE_EMAIL"
        return 409, "Ya existe un registro con esos datos.", "DUPLICATE_RECORD"

    if code == "23503" or "foreign key" in error_text:
        return 409, "No se pudo completar la operación porque falta un registro relacionado.", "FOREIGN_KEY_VIOLATION"

    if code == "23502" or "not-null" in error_text or "null value" in error_text:
        return 400, "Falta completar uno o más campos obligatorios.", "MISSING_REQUIRED_FIELD"

    if code == "23514" or "check constraint" in error_text:
        return 400, "Revisa los datos ingresados. Alguno no cumple las reglas del sistema.", "CHECK_CONSTRAINT_VIOLATION"

    if "violates" in error_text or "constraint" in error_text:
        return 400, "No se pudo completar la operación. Revisa los datos ingresados.", "CONSTRAINT_VIOLATION"

    return 500, "No se pudo procesar la solicitud. Inténtalo nuevamente.", "DATABASE_ERROR"


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    request_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "error_code": f"HTTP_{exc.status_code}",
            "request_id": request_id,
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    request_id = getattr(request.state, "request_id", None)
    errors = [
        {
            "campo": ".".join(str(loc) for loc in err.get("loc", []) if loc != "body"),
            "mensaje": err.get("msg", "Valor inválido"),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Datos de entrada inválidos. Revisa los campos enviados.",
            "error_code": "VALIDATION_ERROR",
            "errors": errors,
            "request_id": request_id,
        },
    )


@app.exception_handler(APIError)
async def supabase_api_error_handler(request: Request, exc: APIError):
    status_code, detail, error_code = _friendly_database_error(exc)
    request_id = getattr(request.state, "request_id", None)
    logger.error("SUPABASE API ERROR [req=%s]: %s: %s", request_id, type(exc).__name__, exc)
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "error_code": error_code, "request_id": request_id},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", None)
    logger.error("GLOBAL EXCEPTION [req=%s]: %s", request_id, traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Ocurrió un error inesperado. Inténtalo nuevamente.",
            "error_code": "INTERNAL_SERVER_ERROR",
            "request_id": request_id,
        },
    )


app.include_router(router)


@app.get("/", tags=["Health"], summary="Información general de la API")
def root():
    return {
        "status": "online",
        "app": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health", tags=["Health"], summary="Estado de salud del servicio (liveness)")
def health():
    return {"status": "healthy"}


@app.get("/ready", tags=["Health"], summary="Verificación de disponibilidad de Supabase (readiness)")
def readiness():
    try:
        client = get_supabase_admin()
        client.schema("usuarios").from_("roles").select("idroles").limit(1).execute()
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        logger.warning("Readiness check failed: %s", exc)
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unavailable"},
        )
