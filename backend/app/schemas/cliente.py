from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import TipoCliente
from app.schemas.factura import CobroRead, FacturaResumen
from app.schemas.taller import PresupuestoResumen
from app.schemas.vehiculo import VehiculoRead


def normalizar_nif(v: str | None) -> str | None:
    """' b-12345678 ' -> 'B12345678'; cadena vacía -> None."""
    if v is None:
        return None
    v = v.replace(" ", "").replace("-", "").upper()
    return v or None


class ClienteBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    nif: str | None = Field(default=None, max_length=20)
    tipo: TipoCliente = TipoCliente.PARTICULAR
    direccion: str | None = Field(default=None, max_length=250)
    codigo_postal: str | None = Field(default=None, max_length=10)
    poblacion: str | None = Field(default=None, max_length=100)
    provincia: str | None = Field(default=None, max_length=100)
    telefono: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=150)
    forma_pago: str | None = Field(default=None, max_length=40)
    dias_pago: int = Field(default=0, ge=0, le=365)
    notas: str | None = None
    activo: bool = True

    @field_validator("nif")
    @classmethod
    def _nif(cls, v: str | None) -> str | None:
        return normalizar_nif(v)


class ClienteCreate(ClienteBase):
    pass


class ClienteUpdate(BaseModel):
    """Actualización parcial: solo se modifican los campos enviados."""

    nombre: str | None = Field(default=None, min_length=1, max_length=200)
    nif: str | None = Field(default=None, max_length=20)
    tipo: TipoCliente | None = None
    direccion: str | None = None
    codigo_postal: str | None = None
    poblacion: str | None = None
    provincia: str | None = None
    telefono: str | None = None
    email: str | None = None
    forma_pago: str | None = None
    dias_pago: int | None = Field(default=None, ge=0, le=365)
    notas: str | None = None
    activo: bool | None = None

    @field_validator("nif")
    @classmethod
    def _nif(cls, v: str | None) -> str | None:
        return normalizar_nif(v)


class ClienteRead(ClienteBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    creado_en: datetime
    actualizado_en: datetime


class ConsentimientoCreate(BaseModel):
    finalidad: str = Field(min_length=1, max_length=40, examples=["comunicaciones_comerciales"])
    otorgado: bool
    canal: str | None = Field(default=None, max_length=30)
    texto: str | None = None


class ConsentimientoRead(ConsentimientoCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha: datetime


class ComunicacionCreate(BaseModel):
    canal: str = Field(pattern="^(email|whatsapp|telefono|otro)$")
    destinatario: str = Field(min_length=1, max_length=150)
    asunto: str | None = Field(default=None, max_length=200)
    mensaje: str | None = None
    estado: str = Field(default="iniciada", max_length=20)


class ComunicacionRead(ComunicacionCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha: datetime
    usuario_id: int | None


class ClienteFichaRead(BaseModel):
    cliente: ClienteRead
    vehiculos: list[VehiculoRead]
    presupuestos: list[PresupuestoResumen]
    facturas: list[FacturaResumen]
    cobros: list[CobroRead]
    comunicaciones: list[ComunicacionRead]
