from enum import Enum
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, field_validator


class MetodoPago(str, Enum):
    efectivo = "Efectivo"
    transferencia = "Transferencia"
    tarjeta_debito = "Tarjeta Débito"
    tarjeta_credito = "Tarjeta Crédito"
    pse = "PSE"
    nequi = "Nequi"
    daviplata = "Daviplata"


_METODO_PAGO_ALIASES = {
    "efectivo": MetodoPago.efectivo.value,
    "transferencia": MetodoPago.transferencia.value,
    "tarjetadebito": MetodoPago.tarjeta_debito.value,
    "tarjeta_debito": MetodoPago.tarjeta_debito.value,
    "debitcard": MetodoPago.tarjeta_debito.value,
    "tarjetacredito": MetodoPago.tarjeta_credito.value,
    "tarjeta_credito": MetodoPago.tarjeta_credito.value,
    "creditcard": MetodoPago.tarjeta_credito.value,
    "pse": MetodoPago.pse.value,
    "nequi": MetodoPago.nequi.value,
    "daviplata": MetodoPago.daviplata.value,
    "nequidaviplata": MetodoPago.nequi.value,
}


class EstadoPago(str, Enum):
    pendiente = "Pendiente"
    confirmada = "Confirmada"
    rechazada = "Rechazada"
    anulada = "Anulada"


class CreateDonacionDTO(BaseModel):
    monto: float
    metodopago: MetodoPago
    propositodonacion: Optional[str] = "Donación voluntaria general"
    anonima: bool = False
    # Solo requeridos si el donante no está autenticado
    nombrecompleto: Optional[str] = None
    correo: Optional[EmailStr] = None

    @field_validator("metodopago", mode="before")
    @classmethod
    def normalize_metodo_pago(cls, value: object) -> object:
        if isinstance(value, str):
            key = value.strip().lower().replace(" ", "").replace("-", "")
            if key in _METODO_PAGO_ALIASES:
                return _METODO_PAGO_ALIASES[key]
        return value

    @field_validator("monto")
    @classmethod
    def monto_positivo(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("El monto debe ser mayor a 0")
        return value


class DonacionResponse(BaseModel):
    iddonaciones: int
    fechadonacion: Optional[str] = None
    monto: float
    estadopago: str
    metodopago: str
    usuarios_idusuarios: Optional[int] = None
    donante_idinvitados: Optional[int] = None
    anonima: str

    model_config = ConfigDict(from_attributes=True)


class DonacionCreatedResponse(BaseModel):
    iddonaciones: int
    mensaje: str
    donacion: DonacionResponse
