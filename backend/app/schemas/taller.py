from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    EstadoOrden,
    EstadoPresupuesto,
    EstadoRecepcion,
    EstadoTarea,
    FinalidadDeposito,
    TipoLinea,
    TipoPresupuesto,
)
from app.schemas.factura import FacturaResumen

NIVELES_COMBUSTIBLE = ["reserva", "1/4", "1/2", "3/4", "lleno"]


class DestinatarioRead(BaseModel):
    nombre_cliente: str
    nif_cliente: str | None
    direccion_cliente: str | None
    telefono_cliente: str | None
    matricula: str
    descripcion_vehiculo: str | None


# --- Recepción ---


class RecepcionCreate(BaseModel):
    cliente_id: int
    vehiculo_id: int
    km: int | None = Field(default=None, ge=0)
    nivel_combustible: str | None = Field(default=None, pattern="^(reserva|1/4|1/2|3/4|lleno)$")
    danos_observados: str | None = None
    objetos_en_vehiculo: str | None = None
    solicitud_cliente: str = Field(min_length=1)
    finalidad: FinalidadDeposito
    fecha_prevista_entrega: date | None = None
    renuncia_piezas: bool = False
    renuncia_presupuesto: bool = False
    autoriza_prueba: bool = False
    observaciones: str | None = None


class RecepcionUpdate(BaseModel):
    km: int | None = Field(default=None, ge=0)
    nivel_combustible: str | None = Field(default=None, pattern="^(reserva|1/4|1/2|3/4|lleno)$")
    danos_observados: str | None = None
    objetos_en_vehiculo: str | None = None
    solicitud_cliente: str | None = Field(default=None, min_length=1)
    fecha_prevista_entrega: date | None = None
    renuncia_piezas: bool | None = None
    autoriza_prueba: bool | None = None
    observaciones: str | None = None


class RecepcionResumen(DestinatarioRead):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    fecha_entrada: datetime
    estado: EstadoRecepcion
    finalidad: FinalidadDeposito
    cliente_id: int
    vehiculo_id: int
    fecha_prevista_entrega: date | None


class RecepcionRead(RecepcionResumen):
    km: int | None
    nivel_combustible: str | None
    danos_observados: str | None
    objetos_en_vehiculo: str | None
    solicitud_cliente: str
    renuncia_piezas: bool
    renuncia_presupuesto: bool
    autoriza_prueba: bool
    firmado_en: datetime | None
    fecha_salida: datetime | None
    observaciones: str | None


# --- Líneas comunes ---


class LineaIn(BaseModel):
    tipo_linea: TipoLinea
    codigo: str | None = Field(default=None, max_length=50)
    descripcion: str = Field(min_length=1, max_length=500)
    cantidad: Decimal = Field(gt=0, description="Horas en mano de obra; unidades en recambios")
    precio_unitario: Decimal | None = Field(
        default=None, ge=0, description="Si se omite en mano de obra, se usa el precio hora del taller"
    )
    descuento: Decimal = Field(default=Decimal(0), ge=0, le=100)
    tipo_iva: Decimal | None = Field(default=None, ge=0, le=100)


class LineaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    orden: int
    tipo_linea: TipoLinea
    codigo: str | None
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal | None
    descuento: Decimal | None
    tipo_iva: Decimal | None
    importe: Decimal | None


class DesgloseIva(BaseModel):
    tipo_iva: Decimal
    base: Decimal
    cuota: Decimal


# --- Presupuesto ---


class PresupuestoCreate(BaseModel):
    recepcion_id: int | None = Field(default=None, description="Si se indica, cliente y vehículo salen de la recepción")
    cliente_id: int | None = None
    vehiculo_id: int | None = None
    km: int | None = Field(default=None, ge=0)
    fecha_prevista_entrega: date | None = None
    observaciones: str | None = None
    lineas: list[LineaIn] = Field(min_length=1)


class AmpliacionCreate(BaseModel):
    observaciones: str = Field(min_length=1, description="Avería detectada")
    lineas: list[LineaIn] = Field(min_length=1)


class PresupuestoUpdate(BaseModel):
    fecha_prevista_entrega: date | None = None
    observaciones: str | None = None
    lineas: list[LineaIn] | None = Field(default=None, min_length=1)


class ComunicacionIn(BaseModel):
    canal: str = Field(min_length=1, max_length=30, examples=["teléfono", "email", "whatsapp", "en persona"])


class PresupuestoResumen(DestinatarioRead):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    tipo: TipoPresupuesto
    estado: EstadoPresupuesto
    fecha: date
    valido_hasta: date
    cliente_id: int
    vehiculo_id: int
    recepcion_id: int | None
    orden_id: int | None
    base_imponible: Decimal
    cuota_iva: Decimal
    total: Decimal


class PresupuestoRead(PresupuestoResumen):
    km: int | None
    fecha_prevista_entrega: date | None
    observaciones: str | None
    comunicado_en: datetime | None
    canal_comunicacion: str | None
    respondido_en: datetime | None
    creado_en: datetime
    lineas: list[LineaRead]
    desglose_iva: list[DesgloseIva]
    comunicado_fuera_de_plazo: bool = Field(
        description="Ampliación comunicada después de 48 horas (RD 1457/1986, art. 14.6)"
    )


# --- Orden de reparación ---


class OrdenCreate(BaseModel):
    recepcion_id: int
    presupuesto_id: int | None = None
    jefe_taller_id: int | None = None
    fecha_prevista: date | None = None
    diagnostico: str | None = None
    observaciones: str | None = None


class OrdenUpdate(BaseModel):
    jefe_taller_id: int | None = None
    fecha_prevista: date | None = None
    diagnostico: str | None = None
    observaciones: str | None = None


class CambioEstadoIn(BaseModel):
    estado: EstadoOrden
    motivo: str | None = None


class EntregaIn(BaseModel):
    km_salida: int | None = Field(default=None, ge=0)
    piezas_entregadas: bool = Field(description="Piezas sustituidas entregadas al cliente (art. 9.5)")


class TareaIn(BaseModel):
    descripcion: str = Field(min_length=1, max_length=500)
    horas_previstas: Decimal | None = Field(default=None, ge=0)
    empleado_id: int | None = None
    observaciones: str | None = None


class TareaUpdate(BaseModel):
    descripcion: str | None = Field(default=None, min_length=1, max_length=500)
    horas_previstas: Decimal | None = Field(default=None, ge=0)
    empleado_id: int | None = None
    estado: EstadoTarea | None = None
    observaciones: str | None = None


class ParteIn(BaseModel):
    """Parte manual. Sin `fin`, queda abierto (fichaje en curso)."""

    empleado_id: int | None = Field(default=None, description="Por defecto, el empleado del usuario")
    inicio: datetime
    fin: datetime | None = None
    notas: str | None = Field(default=None, max_length=250)


class ParteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tarea_id: int
    empleado_id: int
    inicio: datetime
    fin: datetime | None
    horas: Decimal | None
    notas: str | None


class TareaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    descripcion: str
    horas_previstas: Decimal | None
    horas_reales: Decimal
    empleado_id: int | None
    estado: EstadoTarea
    observaciones: str | None
    partes: list[ParteRead]


class OrdenResumen(DestinatarioRead):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    estado: EstadoOrden
    cliente_id: int
    vehiculo_id: int
    recepcion_id: int | None
    fecha_apertura: datetime
    fecha_prevista: date | None
    total: Decimal | None


class OrdenRead(OrdenResumen):
    presupuesto_id: int | None
    jefe_taller_id: int | None
    km_entrada: int | None
    km_salida: int | None
    trabajo_solicitado: str | None
    diagnostico: str | None
    observaciones: str | None
    fecha_terminacion: datetime | None
    fecha_aviso_recogida: datetime | None
    fecha_entrega: datetime | None
    piezas_entregadas: bool | None
    renuncia_piezas: bool
    base_imponible: Decimal | None
    cuota_iva: Decimal | None
    lineas: list[LineaRead]
    tareas: list[TareaRead]
    ampliaciones: list[PresupuestoResumen]
    dias_estancia_cobrables: int = Field(
        description="Días hábiles tras los 3 primeros desde el aviso de recogida (art. 15.2)"
    )
    facturas: list[FacturaResumen] = []
