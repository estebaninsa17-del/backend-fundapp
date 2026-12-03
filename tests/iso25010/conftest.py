"""Fixtures de la suite ISO/IEC 25010: app real + repositorios en memoria + tokens JWT."""
import os
from types import SimpleNamespace

os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_KEY", "test-anon-key")
os.environ.setdefault("SUPABASE_SERVICE_KEY", "test-service-key")
os.environ.setdefault("JWT_SECRET", "test-secret-key-iso25010-2026-abcdefghijkl")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api.v1 import (  # noqa: E402
    actividades as r_act, asistencias as r_asi, auth as r_auth, certificados as r_cer,
    donaciones as r_don, postulaciones as r_pos, voluntarios as r_vol,
)
from app.core.middleware import AuthRateLimitMiddleware  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.main import app  # noqa: E402
from app.services.actividad_service import ActividadService  # noqa: E402
from app.services.asistencia_service import AsistenciaService  # noqa: E402
from app.services.auth_service import AuthService  # noqa: E402
from app.services.certificado_service import CertificadoService  # noqa: E402
from app.services.donacion_service import DonacionService  # noqa: E402
from app.services.voluntario_service import VoluntarioService  # noqa: E402

from fakes import (  # noqa: E402
    FakeActividadRepo, FakeAsistenciaRepo, FakeCertificadoRepo, FakeDonacionRepo,
    FakeUsuarioRepo, FakeVoluntarioRepo,
)

# raise_server_exceptions=False: permite verificar la respuesta 500 real que ve el cliente.
client = TestClient(app, raise_server_exceptions=False)


def reset_rate_limit() -> None:
    """El limitador es estado global del proceso; se reinicia entre pruebas."""
    if app.middleware_stack is None:
        app.middleware_stack = app.build_middleware_stack()
    node = app.middleware_stack
    while node is not None:
        if isinstance(node, AuthRateLimitMiddleware):
            node._hits.clear()
            return
        node = getattr(node, "app", None)


@pytest.fixture
def env(monkeypatch):
    reset_rate_limit()
    repos = SimpleNamespace(
        usuario=FakeUsuarioRepo(), actividad=FakeActividadRepo(), voluntario=FakeVoluntarioRepo(),
        asistencia=FakeAsistenciaRepo(), donacion=FakeDonacionRepo(), cert=FakeCertificadoRepo(),
    )
    monkeypatch.setattr(r_auth, "_service",
                        lambda: AuthService(repos.usuario, repos.donacion, repos.cert, repos.asistencia))
    monkeypatch.setattr(r_act, "_service", lambda: ActividadService(repos.actividad))
    monkeypatch.setattr(r_pos, "_service", lambda: VoluntarioService(repos.voluntario, repos.actividad))
    monkeypatch.setattr(r_vol, "_service", lambda: VoluntarioService(repos.voluntario, repos.actividad))
    monkeypatch.setattr(r_asi, "_service", lambda: AsistenciaService(repos.asistencia, repos.actividad))
    monkeypatch.setattr(r_don, "_service", lambda: DonacionService(repos.donacion, repos.usuario))
    monkeypatch.setattr(r_cer, "_service",
                        lambda: CertificadoService(repos.cert, repos.donacion, repos.usuario,
                                                   repos.voluntario, repos.actividad))

    def token(uid=1, rol="voluntario"):
        return create_access_token({"sub": str(uid), "id": uid, "idusuarios": uid, "rol": rol,
                                    "esAdmin": rol == "admin", "es_admin": rol == "admin"})

    def auth(uid=1, rol="voluntario"):
        return {"Authorization": f"Bearer {token(uid, rol)}"}

    return SimpleNamespace(
        client=client, repos=repos, token=token, auth=auth,
        vol=lambda: auth(1, "voluntario"), admin=lambda: auth(2, "admin"),
    )
