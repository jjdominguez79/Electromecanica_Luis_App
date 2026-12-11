from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class LineaFacturaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    orden: int
    codigo: str | None
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    tipo_iva: Decimal
    importe: Decimal


class FacturaResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    serie: str
    numero: int
    fecha: date
    cliente_id: int | None
    nombre_cliente: str
    nif_cliente: str | None
    matricula: str | None
    base_imponible: Decimal
    cuota_iva: Decimal
    total: Decimal
    origen: str


class FacturaRead(FacturaResumen):
    direccion_cliente: str | None
    vehiculo_id: int | None
    lineas: list[LineaFacturaRead]
