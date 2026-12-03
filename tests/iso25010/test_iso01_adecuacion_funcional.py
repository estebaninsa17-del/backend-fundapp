"""ISO/IEC 25010 · Adecuación Funcional (completitud, corrección, pertinencia)."""
import pytest

from app.core.utils import calculate_haversine_distance, is_within_geofence
from helpers import defect

REG = {"nombrecompleto": "Ana Gómez", "numerodocumento": "555123456", "tipodocumento": "CC",
       "email": "ana@correo.com", "password": "Segura#2026"}
CHECKIN = {"actividades_idactividades": 10, "lat_registrada": 4.7110, "lng_registrada": -74.0721}


# ───────────── Autenticación y perfil ─────────────
class TestAutenticacion:
    def test_AF01_login_exitoso(self, env):
        r = env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com", "password": "123456"})
        assert r.status_code == 200
        b = r.json()
        assert b["token_type"] == "bearer" and b["access_token"]
        assert b["user"]["idusuarios"] == 1 and b["user"]["rol"] == "voluntario"
        assert "contrasena" not in r.text

    def test_AF02_login_admin_devuelve_rol_admin(self, env):
        r = env.client.post("/api/v1/auth/login", json={"email": "admin@fundapp.org", "password": "admin123"})
        assert r.status_code == 200 and r.json()["user"]["esAdmin"] is True

    def test_AF03_login_ignora_mayusculas_del_correo(self, env):
        r = env.client.post("/api/v1/auth/login", json={"email": "LUIS@CORREO.COM", "password": "123456"})
        assert r.status_code == 200

    def test_AF04_credenciales_invalidas_mismo_mensaje(self, env):
        mala_clave = env.client.post("/api/v1/auth/login", json={"email": "luis@correo.com", "password": "x"})
        sin_usuario = env.client.post("/api/v1/auth/login", json={"email": "nadie@correo.com", "password": "x"})
        assert mala_clave.status_code == sin_usuario.status_code == 401
        assert mala_clave.json()["detail"] == sin_usuario.json()["detail"]  # evita enumeración por mensaje

    def test_AF05_registro_exitoso(self, env):
        r = env.client.post("/api/v1/auth/register", json=REG)
        assert r.status_code == 201
        assert r.json()["user"]["correo"] == "ana@correo.com" and r.json()["user"]["rol"] == "voluntario"

    def test_AF06_registro_correo_duplicado_409(self, env):
        r = env.client.post("/api/v1/auth/register", json={**REG, "email": "luis@correo.com"})
        assert r.status_code == 409

    def test_AF07_registro_documento_duplicado_409(self, env):
        r = env.client.post("/api/v1/auth/register", json={**REG, "numerodocumento": "1020304050"})
        assert r.status_code == 409

    def test_AF08_registro_documento_no_numerico_422(self, env):
        assert env.client.post("/api/v1/auth/register", json={**REG, "numerodocumento": "12A45"}).status_code == 422

    def test_AF09_perfil_get_y_patch(self, env):
        assert env.client.get("/api/v1/auth/me", headers=env.vol()).json()["correo"] == "luis@correo.com"
        r = env.client.patch("/api/v1/auth/me", headers=env.vol(), json={"ciudad": "Cali"})
        assert r.status_code == 200 and r.json()["ciudad"] == "Cali"

    def test_AF10_patch_perfil_vacio_400(self, env):
        assert env.client.patch("/api/v1/auth/me", headers=env.vol(), json={}).status_code == 400

    def test_AF11_perfil_de_usuario_inexistente_404(self, env):
        assert env.client.get("/api/v1/auth/me", headers=env.auth(99)).status_code == 404


# ───────────── Actividades ─────────────
class TestActividades:
    def test_AF12_listado_publico_y_filtros(self, env):
        c = env.client
        assert len(c.get("/api/v1/actividades/").json()) == 3
        assert [a["idactividades"] for a in c.get("/api/v1/actividades/?q=reforest").json()] == [10]
        assert [a["idactividades"] for a in c.get("/api/v1/actividades/?categoria=Limpieza").json()] == [11]
        assert len(c.get("/api/v1/actividades/?categoria=Todos").json()) == 3

    def test_AF13_detalle_y_404(self, env):
        assert env.client.get("/api/v1/actividades/10").status_code == 200
        assert env.client.get("/api/v1/actividades/9999").status_code == 404

    def test_AF14_crear_actividad_admin_con_alias_movil(self, env):
        r = env.client.post("/api/v1/actividades/", headers=env.admin(),
                            json={"titulo": "Taller de compostaje", "fecha": "2026-12-01", "cupos_totales": 15})
        assert r.status_code == 201
        assert r.json()["nombreactividad"] == "Taller de compostaje" and r.json()["cuposdisponibles"] == 15

    def test_AF15_actualizar_y_eliminar_admin(self, env):
        assert env.client.patch("/api/v1/actividades/10", headers=env.admin(),
                                json={"descripcion": "Nueva"}).json()["descripcion"] == "Nueva"
        assert env.client.patch("/api/v1/actividades/10", headers=env.admin(), json={}).status_code == 400
        assert env.client.delete("/api/v1/actividades/10", headers=env.admin()).status_code == 200
        assert env.client.delete("/api/v1/actividades/10", headers=env.admin()).status_code == 404


# ───────────── Postulaciones ─────────────
class TestPostulaciones:
    def test_AF16_postular_ok_y_duplicado(self, env):
        body = {"actividades_idactividades": 10, "comentario": "Quiero ayudar"}
        assert env.client.post("/api/v1/postulaciones/", headers=env.vol(), json=body).status_code == 201
        assert env.client.post("/api/v1/postulaciones/", headers=env.vol(), json=body).status_code == 409

    def test_AF17_postular_actividad_inexistente_404(self, env):
        r = env.client.post("/api/v1/postulaciones/", headers=env.vol(), json={"actividades_idactividades": 999})
        assert r.status_code == 404

    @pytest.mark.parametrize("entrada,esperado", [("aprobada", "Aprobado"), ("RECHAZADO", "Rechazado"),
                                                  ("completada", "Completado"), ("cancelado", "Cancelada")])
    def test_AF18_estados_se_normalizan(self, env, entrada, esperado):
        env.client.post("/api/v1/postulaciones/", headers=env.vol(), json={"actividades_idactividades": 10})
        r = env.client.patch("/api/v1/postulaciones/1/estado", headers=env.admin(), json={"estado": entrada})
        assert r.status_code == 200 and r.json()["estadopostulacion"] == esperado

    def test_AF19_estado_invalido_400_y_postulacion_inexistente_404(self, env):
        env.client.post("/api/v1/postulaciones/", headers=env.vol(), json={"actividades_idactividades": 10})
        assert env.client.patch("/api/v1/postulaciones/1/estado", headers=env.admin(),
                                json={"estado": "Quizas"}).status_code == 400
        assert env.client.patch("/api/v1/postulaciones/77/estado", headers=env.admin(),
                                json={"estado": "Aprobado"}).status_code == 404

    def test_AF20_voluntario_solo_ve_las_suyas(self, env):
        env.client.post("/api/v1/postulaciones/", headers=env.vol(), json={"actividades_idactividades": 10})
        env.client.post("/api/v1/postulaciones/", headers=env.auth(4), json={"actividades_idactividades": 10})
        mias = env.client.get("/api/v1/postulaciones/", headers=env.vol()).json()
        todas = env.client.get("/api/v1/postulaciones/", headers=env.admin()).json()
        assert len(mias) == 1 and mias[0]["usuarios_idusuarios"] == 1 and len(todas) == 2


# ───────────── Asistencias GPS ─────────────
class TestAsistencias:
    def test_AF21_geofence_dentro_del_radio(self, env):
        r = env.client.post("/api/v1/asistencias/", headers=env.vol(),
                            json={**CHECKIN, "lat_registrada": 4.7118})  # ≈ 89 m, radio 100 m
        assert r.status_code == 201 and r.json()["distancia_metros"] <= 100

    def test_AF22_geofence_fuera_del_radio(self, env):
        r = env.client.post("/api/v1/asistencias/", headers=env.vol(),
                            json={**CHECKIN, "lat_registrada": 4.7120})  # ≈ 111 m
        assert r.status_code == 400 and "Fuera del rango" in r.json()["detail"]

    def test_AF23_checkin_actividad_inexistente_404(self, env):
        r = env.client.post("/api/v1/asistencias/", headers=env.vol(), json={**CHECKIN, "actividades_idactividades": 999})
        assert r.status_code == 404

    def test_AF24_checkout_propietario_y_ajeno(self, env):
        aid = env.client.post("/api/v1/asistencias/", headers=env.vol(), json=CHECKIN).json()["id"]
        out = {"pasos_sesion": 1200, "distancia_km": 0.9, "calorias": 55}
        assert env.client.patch(f"/api/v1/asistencias/{aid}", headers=env.auth(4), json=out).status_code == 403
        r = env.client.patch(f"/api/v1/asistencias/{aid}", headers=env.vol(), json=out)
        assert r.status_code == 200 and r.json()["pasos_sesion"] == 1200 and r.json()["check_out_at"]

    def test_AF25_checkout_inexistente_404_y_valores_negativos_422(self, env):
        assert env.client.patch("/api/v1/asistencias/no-existe", headers=env.vol(), json={}).status_code == 404
        assert env.client.patch("/api/v1/asistencias/x", headers=env.vol(), json={"pasos_sesion": -5}).status_code == 422

    def test_AF26_voluntario_solo_ve_sus_asistencias(self, env):
        env.client.post("/api/v1/asistencias/", headers=env.vol(), json=CHECKIN)
        env.client.post("/api/v1/asistencias/", headers=env.auth(4), json=CHECKIN)
        assert len(env.client.get("/api/v1/asistencias/", headers=env.vol()).json()) == 1
        assert len(env.client.get("/api/v1/asistencias/", headers=env.admin()).json()) == 2


# ───────────── Donaciones ─────────────
class TestDonaciones:
    def test_AF27_donacion_autenticada(self, env):
        r = env.client.post("/api/v1/donaciones/", headers=env.vol(), json={"monto": 50000, "metodopago": "Nequi"})
        assert r.status_code == 201 and r.json()["donacion"]["monto"] == 50000

    def test_AF28_donante_invitado_requiere_nombre_y_correo(self, env):
        assert env.client.post("/api/v1/donaciones/", json={"monto": 1000, "metodopago": "PSE"}).status_code == 400
        r = env.client.post("/api/v1/donaciones/", json={"monto": 1000, "metodopago": "PSE",
                                                         "nombrecompleto": "Invitado", "correo": "inv@correo.com"})
        assert r.status_code == 201

    @pytest.mark.parametrize("monto", [0, -1, -5000.5])
    def test_AF29_monto_no_positivo_422(self, env, monto):
        r = env.client.post("/api/v1/donaciones/", headers=env.vol(), json={"monto": monto, "metodopago": "PSE"})
        assert r.status_code == 422

    def test_AF30_metodo_de_pago_invalido_422(self, env):
        r = env.client.post("/api/v1/donaciones/", headers=env.vol(), json={"monto": 10, "metodopago": "Bitcoin"})
        assert r.status_code == 422

    def test_AF31_listado_por_rol(self, env):
        env.client.post("/api/v1/donaciones/", headers=env.vol(), json={"monto": 10, "metodopago": "PSE"})
        env.client.post("/api/v1/donaciones/", headers=env.auth(4), json={"monto": 20, "metodopago": "PSE"})
        assert len(env.client.get("/api/v1/donaciones/", headers=env.vol()).json()) == 1
        assert len(env.client.get("/api/v1/donaciones/", headers=env.admin()).json()) == 2


# ───────────── Certificados ─────────────
class TestCertificados:
    def test_AF32_emitir_certificado_admin(self, env):
        r = env.client.post("/api/v1/certificados/", headers=env.admin(),
                            json={"usuarios_idusuarios": 1, "actividades_idactividades": 10})
        assert r.status_code == 201 and r.json()["actividadasociada"] == "Reforestación Cuenca Alta"

    def test_AF33_emitir_con_usuario_o_actividad_inexistente_404(self, env):
        h = env.admin()
        assert env.client.post("/api/v1/certificados/", headers=h,
                               json={"usuarios_idusuarios": 999, "actividades_idactividades": 10}).status_code == 404
        assert env.client.post("/api/v1/certificados/", headers=h,
                               json={"usuarios_idusuarios": 1, "actividades_idactividades": 999}).status_code == 404

    def test_AF34_validacion_publica_por_documento(self, env):
        ok = env.client.post("/api/v1/certificados/validar", json={"numerodocumento": 1020304050, "tipodocumento": "CC"})
        assert ok.status_code == 200 and "contrasena" not in ok.text
        no = env.client.post("/api/v1/certificados/validar", json={"numerodocumento": 1, "tipodocumento": "CC"})
        assert no.status_code == 404

    def test_AF35_inactivo_no_se_valida(self, env):
        r = env.client.post("/api/v1/certificados/validar", json={"numerodocumento": 33333333, "tipodocumento": "CC"})
        assert r.status_code == 404


# ───────────── Geolocalización (corrección numérica) ─────────────
class TestHaversine:
    def test_AF36_distancia_conocida_bogota_medellin(self):
        d = calculate_haversine_distance(4.7110, -74.0721, 6.2442, -75.5812)
        assert d == pytest.approx(238_673, abs=1_000)

    def test_AF37_propiedades_matematicas(self):
        assert calculate_haversine_distance(4.7, -74.0, 4.7, -74.0) == 0
        a = calculate_haversine_distance(4.7, -74.0, 6.2, -75.5)
        b = calculate_haversine_distance(6.2, -75.5, 4.7, -74.0)
        assert a == pytest.approx(b)

    def test_AF38_limite_del_radio(self):
        assert is_within_geofence(4.7110, -74.0721, 4.7118, -74.0721, 100) is True
        assert is_within_geofence(4.7110, -74.0721, 4.7120, -74.0721, 100) is False


# ═════════════ DEFECTOS CONFIRMADOS POR ANÁLISIS (xfail = comportamiento correcto aún no implementado) ═════════════
class TestDefectosFuncionales:
    def test_AFD01_cuenta_inactiva_no_debe_autenticarse(self, env):
        r = env.client.post("/api/v1/auth/login", json={"email": "inactivo@correo.com", "password": "clave789"})
        assert r.status_code in (401, 403)

    @defect("D-02 horas_acumuladas = nº asistencias × 4 (valor fijo, ignora check-out)", "Media")
    def test_AFD02_horas_no_se_inventan(self, env):
        env.client.post("/api/v1/asistencias/", headers=env.vol(), json=CHECKIN)  # check-in sin check-out
        assert env.client.get("/api/v1/auth/me", headers=env.vol()).json()["horas_acumuladas"] == 0

    def test_AFD03_checkin_sin_coordenadas_de_actividad_no_debe_aceptarse(self, env):
        r = env.client.post("/api/v1/asistencias/", headers=env.vol(),
                            json={"actividades_idactividades": 11, "lat_registrada": 10.0, "lng_registrada": -70.0})
        assert r.status_code in (400, 409, 422)

    @defect("D-04 Se permite hacer check-out repetidas veces", "Media")
    def test_AFD04_doble_checkout_rechazado(self, env):
        aid = env.client.post("/api/v1/asistencias/", headers=env.vol(), json=CHECKIN).json()["id"]
        env.client.patch(f"/api/v1/asistencias/{aid}", headers=env.vol(), json={"pasos_sesion": 10})
        assert env.client.patch(f"/api/v1/asistencias/{aid}", headers=env.vol(),
                                json={"pasos_sesion": 99999}).status_code == 409

    @defect("D-05 No se valida cupos disponibles al postular", "Media")
    def test_AFD05_actividad_sin_cupos_rechaza_postulacion(self, env):
        r = env.client.post("/api/v1/postulaciones/", headers=env.vol(), json={"actividades_idactividades": 12})
        assert r.status_code in (409, 422)

    @defect("D-06 monto=Infinity/NaN provoca HTTP 500", "Media")
    @pytest.mark.parametrize("valor", ["Infinity", "NaN"])
    def test_AFD06_monto_no_finito_no_provoca_500(self, env, valor):
        r = env.client.post("/api/v1/donaciones/", headers={**env.vol(), "Content-Type": "application/json"},
                            content=('{"monto": %s, "metodopago": "PSE"}' % valor).encode())
        assert r.status_code == 422
