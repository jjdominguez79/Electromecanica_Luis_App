import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator


def normalizar_matricula(v: str) -> str:
    """'1234 abc' / '1234-ABC' -> '1234ABC'."""
    return re.sub(r"[\s\-]", "", v).upper()


class VehiculoBase(BaseModel):
    cliente_id: int | None = None
    matricula: str = Field(min_length=1, max_length=15)
    marca: str | None = Field(default=None, max_length=60)
    modelo: str | None = Field(default=None, max_length=80)
    version: str | None = Field(default=None, max_length=80)
    motor: str | None = Field(default=None, max_length=40)
    combustible: str | None = Field(default=None, max_length=20)
    bastidor: str | None = Field(default=None, max_length=17)
    anio: int | None = Field(default=None, ge=1900, le=2100)
    fecha_matriculacion: date | None = None
    proxima_itv: date | None = None
    km_actuales: int | None = Field(default=None, ge=0)
    notas: str | None = None

    @field_validator("matricula")
    @classmethod
    def _matricula(cls, v: str) -> str:
        return normalizar_matricula(v)


class VehiculoCreate(VehiculoBase):
    pass


class VehiculoUpdate(BaseModel):
    cliente_id: int | None = None
    matricula: str | None = Field(default=None, min_length=1, max_length=15)
    marca: str | None = None
    modelo: str | None = None
    version: str | None = None
    motor: str | None = None
    combustible: str | None = None
    bastidor: str | None = None
    anio: int | None = Field(default=None, ge=1900, le=2100)
    fecha_matriculacion: date | None = None
    proxima_itv: date | None = None
    km_actuales: int | None = Field(default=None, ge=0)
    notas: str | None = None

    @field_validator("matricula")
    @classmethod
    def _matricula(cls, v: str | None) -> str | None:
        return normalizar_matricula(v) if v is not None else None


class VehiculoRead(VehiculoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class TitularRead(BaseModel):
    cliente_id: int
    nombre: str
    desde: date
    hasta: date | None


class LecturaKmRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fecha: date
    km: int
    origen: str


class HistorialVehiculo(BaseModel):
    vehiculo: "VehiculoRead"
    titulares: list[TitularRead]
    lecturas_km: list[LecturaKmRead]
    recepciones: list["RecepcionResumen"]
    ordenes: list["OrdenResumen"]
    facturas: list["FacturaResumen"]


from app.schemas.factura import FacturaResumen  # noqa: E402
from app.schemas.taller import OrdenResumen, RecepcionResumen  # noqa: E402

HistorialVehiculo.model_rebuild()
