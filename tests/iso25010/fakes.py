"""Repositorios en memoria: permiten probar API + servicios sin Supabase."""
import copy


class FakeUsuarioRepo:
    def __init__(self):
        from app.core.security import hash_password
        self.users = [
            {"idusuarios": 1, "nombrecompleto": "Luis Fernando Pérez", "numerodocumento": 1020304050,
             "tipodocumento": "CC", "correo": "luis@correo.com", "contrasena": hash_password("123456"),
             "telefono": 3124567890, "direccion": "Calle 1", "ciudad": "Bogotá",
             "estadodecuenta": "Activo", "fecharegisto": "2026-01-10"},
            {"idusuarios": 2, "nombrecompleto": "Admin Biosferas", "numerodocumento": 99999999,
             "tipodocumento": "CC", "correo": "admin@fundapp.org", "contrasena": hash_password("admin123"),
             "estadodecuenta": "Activo", "fecharegisto": "2026-01-01"},
            {"idusuarios": 3, "nombrecompleto": "Cuenta Inactiva", "numerodocumento": 33333333,
             "tipodocumento": "CC", "correo": "inactivo@correo.com", "contrasena": hash_password("clave789"),
             "estadodecuenta": "Inactivo", "fecharegisto": "2026-01-02"},
            {"idusuarios": 4, "nombrecompleto": "Otra Persona", "numerodocumento": 44444444,
             "tipodocumento": "CC", "correo": "otra@correo.com", "contrasena": hash_password("otra1234"),
             "estadodecuenta": "Activo", "fecharegisto": "2026-01-03"},
        ]

    def find_by_email(self, correo):
        return copy.deepcopy(next((u for u in self.users if u["correo"] == correo), None))

    def find_by_id(self, idusuarios):
        return copy.deepcopy(next((u for u in self.users if u["idusuarios"] == idusuarios), None))

    def find_by_documento(self, numerodocumento, tipodocumento):
        return copy.deepcopy(next((u for u in self.users if u["numerodocumento"] == numerodocumento
                                   and u["tipodocumento"] == tipodocumento
                                   and u["estadodecuenta"] == "Activo"), None))

    def find_by_numero_documento(self, numerodocumento):
        return copy.deepcopy(next((u for u in self.users if u["numerodocumento"] == numerodocumento), None))

    def create(self, data):
        row = {"idusuarios": max(u["idusuarios"] for u in self.users) + 1, **data}
        self.users.append(row)
        return copy.deepcopy(row)

    def update(self, idusuarios, data):
        for u in self.users:
            if u["idusuarios"] == idusuarios:
                u.update(data)
                return copy.deepcopy(u)
        return {}

    def get_role(self, idusuarios):
        return "admin" if idusuarios == 2 else "voluntario"


class FakeActividadRepo:
    def __init__(self):
        base = {"fechafin": None, "ubicaciones_idubicaciones": 1, "nombreubicacion": "Bogotá",
                "direccionubicacion": "Cra 1"}
        self.items = [
            {**base, "idactividades": 10, "nombreactividad": "Reforestación Cuenca Alta",
             "descripcion": "Siembra de árboles nativos", "fechainicio": "2026-10-15", "cuposdisponibles": 20,
             "latitud": 4.7110, "longitud": -74.0721, "radio_permitido_metros": 100, "categoria": "Reforestación"},
            # Sin coordenadas ni radio: sirve para probar el bypass del geofencing
            {**base, "idactividades": 11, "nombreactividad": "Limpieza de Río",
             "descripcion": "Recolección de residuos", "fechainicio": "2026-10-20", "cuposdisponibles": 20,
             "latitud": None, "longitud": None, "radio_permitido_metros": None, "categoria": "Limpieza"},
            # Sin cupos
            {**base, "idactividades": 12, "nombreactividad": "Jornada Lúdica",
             "descripcion": "Actividad con niños", "fechainicio": "2026-10-25", "cuposdisponibles": 0,
             "latitud": 4.7110, "longitud": -74.0721, "radio_permitido_metros": 100, "categoria": "Educación"},
        ]

    def find_all(self):
        return copy.deepcopy(self.items)

    def find_by_id(self, idactividades):
        return copy.deepcopy(next((a for a in self.items if a["idactividades"] == idactividades), None))

    def create(self, data):
        row = {"idactividades": max(a["idactividades"] for a in self.items) + 1, **data}
        self.items.append(row)
        return copy.deepcopy(row)

    def update(self, idactividades, data):
        for a in self.items:
            if a["idactividades"] == idactividades:
                a.update(data)
                return copy.deepcopy(a)
        return {}

    def delete(self, idactividades):
        self.items = [a for a in self.items if a["idactividades"] != idactividades]


class FakeVoluntarioRepo:
    def __init__(self):
        self.voluntarios = [{"idvoluntarios": 5, "usuarios_idusuarios": 1}]
        self.postulaciones = []

    def get_or_create_voluntario(self, idusuarios):
        found = next((v for v in self.voluntarios if v["usuarios_idusuarios"] == idusuarios), None)
        if found:
            return found
        row = {"idvoluntarios": len(self.voluntarios) + 10, "usuarios_idusuarios": idusuarios}
        self.voluntarios.append(row)
        return row

    def list_all(self):
        return list(self.voluntarios)

    def find_all_postulaciones(self):
        return list(self.postulaciones)

    def find_postulaciones_by_usuario(self, idusuarios):
        return [p for p in self.postulaciones if p["usuarios_idusuarios"] == idusuarios]

    def find_postulacion_existente(self, idvoluntarios, idactividad):
        return next((p for p in self.postulaciones if p["voluntarios_idvoluntarios"] == idvoluntarios
                     and p["actividades_idactividades"] == idactividad), None)

    def create_postulacion(self, data):
        row = {"idpostulaciones": len(self.postulaciones) + 1, "fechapostulacion": "2026-10-01", **data}
        self.postulaciones.append(row)
        return row

    def update_estado(self, idpostulaciones, estadopostulacion):
        for p in self.postulaciones:
            if p["idpostulaciones"] == idpostulaciones:
                p["estadopostulacion"] = estadopostulacion
                return p
        return {}


class FakeAsistenciaRepo:
    def __init__(self):
        self.rows = []

    def find_all(self, idusuarios=None):
        if idusuarios is None:
            return list(self.rows)
        return [r for r in self.rows if r["usuarios_idusuarios"] == idusuarios]

    def find_by_id(self, asistencia_id):
        return next((r for r in self.rows if r["id"] == asistencia_id), None)

    def create(self, data):
        self.rows.append(data)
        return data

    def update(self, asistencia_id, data):
        row = self.find_by_id(asistencia_id)
        if not row:
            return {}
        row.update(data)
        return row


class FakeDonacionRepo:
    def __init__(self):
        self.rows = []

    def find_all(self):
        return list(self.rows)

    def find_by_usuario(self, idusuarios):
        return [r for r in self.rows if r["usuarios_idusuarios"] == idusuarios]

    def find_confirmed_by_usuario(self, idusuarios):
        return [r for r in self.rows if r["usuarios_idusuarios"] == idusuarios and r["estadopago"] == "Confirmada"]

    def create_donante(self, proposito, idusuarios):
        return {"idinvitados": 1, "propositodonacion": proposito, "usuarios_idusuarios": idusuarios}

    def create_donacion(self, data):
        row = {"iddonaciones": len(self.rows) + 1, "fechadonacion": "2026-10-02", **data}
        self.rows.append(row)
        return row


class FakeCertificadoRepo:
    def __init__(self):
        self.rows = []

    def find_all(self):
        return list(self.rows)

    def find_by_usuario(self, idusuarios):
        return [r for r in self.rows if r["usuarios_idusuarios"] == idusuarios]

    def create(self, data):
        row = {"idcertificados": len(self.rows) + 1, **data}
        self.rows.append(row)
        return row
