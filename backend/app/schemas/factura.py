from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import CausaRectificacion, MedioPago, TipoFactura, TipoLinea, TipoMovimientoCaja


class LineaFacturaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    orden: int
    tipo_linea: str
    codigo: str | None
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    descuento: Decimal
    tipo_iva: Decimal
    importe: Decimal


class FacturaResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    serie: str
    numero: int
    codigo: str
    fecha: date
    ejercicio: int | None
    tipo: str
    estado: str
    cliente_id: int | None
    nombre_cliente: str
    nif_cliente: str | None
    matricula: str | None
    base_imponible: Decimal
    cuota_iva: Decimal
    total: Decimal
    origen: str
    importe_cobrado: Decimal
    pendiente: Decimal
    estado_cobro: str
    fecha_vencimiento: date | None
    estado_verifactu: str | None = None


class CobroRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    factura_id: int
    fecha: date
    importe: Decimal
    medio: str
    referencia: str | None
    notas: str | None
    anulado: bool
    sesion_caja_id: int | None
    creado_en: datetime


class RegistroVerifactuRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    factura_id: int
    tipo: str
    num_serie: str
    fecha_expedicion: date
    tipo_factura: str | None
    importe_total: Decimal | None
    huella: str
    huella_anterior: str | None
    fecha_hora_huso: str
    entorno: str
    estado: str
    subsanacion: bool
    codigo_error: int | None
    descripcion_error: str | None
    creado_en: datetime


class FacturaRead(FacturaResumen):
    direccion_cliente: str | None
    vehiculo_id: int | None
    orden_reparacion_id: int | None
    factura_rectificada_id: int | None
    causa_rectificacion: str | None
    motivo_rectificacion: str | None
    descripcion_operacion: str | None
    fecha_operacion: date | None
    forma_pago: str | None
    emitida_en: datetime | None
    lineas: list[LineaFacturaRead]
    cobros: list[CobroRead]
    rectificativas: list[FacturaResumen] = []
    registros_verifactu: list[RegistroVerifactuRead] = []
    url_qr: str | None = None


class FacturarOrdenIn(BaseModel):
    tipo: TipoFactura = Field(TipoFactura.ORDINARIA, description="ordinaria o simplificada")
    fecha: date | None = Field(None, description="Por defecto, hoy")
    serie_codigo: str | None = Field(
        None, min_length=1, max_length=10, pattern=r"^[A-Za-z0-9_-]+$",
        description="Código de una serie activa del ejercicio; por defecto F o FS",
    )
    fecha_operacion: date | None = Field(None, description="Solo si es distinta de la de expedición")
    descripcion_operacion: str | None = Field(None, max_length=500)
    forma_pago: MedioPago | None = None
    fecha_vencimiento: date | None = None

    @model_validator(mode="after")
    def _tipo(self):
        if self.tipo == TipoFactura.RECTIFICATIVA:
            raise ValueError("Las rectificativas se emiten desde la factura original")
        return self


class LineaRectificativaIn(BaseModel):
    tipo_linea: TipoLinea = TipoLinea.OTROS
    codigo: str | None = Field(None, max_length=50)
    descripcion: str = Field(min_length=1, max_length=500)
    cantidad: Decimal
    precio_unitario: Decimal
    descuento: Decimal = Field(Decimal(0), ge=0, le=100)
    tipo_iva: Decimal = Field(ge=0, le=100)


class RectificativaIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=250)
    causa: CausaRectificacion = CausaRectificacion.R1
    lineas: list[LineaRectificativaIn] | None = Field(
        None,
        description="Diferencias a rectificar (importes en negativo para minorar). "
        "Si se omite, se anula la factura por su importe total.",
    )


class CobroIn(BaseModel):
    fecha: date | None = None
    importe: Decimal = Field(description="Negativo para devoluciones (rectificativas)")
    medio: MedioPago
    referencia: str | None = Field(None, max_length=100)
    notas: str | None = Field(None, max_length=250)

    @model_validator(mode="after")
    def _no_cero(self):
        if self.importe == 0:
            raise ValueError("El importe no puede ser cero")
        if self.medio == MedioPago.COMPENSACION:
            raise ValueError("Las compensaciones las genera la aplicación al emitir rectificativas")
        return self


# --- Caja ---


class AbrirCajaIn(BaseModel):
    saldo_inicial: Decimal | None = Field(None, ge=0, description="Por defecto, lo contado en el último cierre")


class MovimientoCajaIn(BaseModel):
    tipo: TipoMovimientoCaja
    concepto: str = Field(min_length=1, max_length=250)
    importe: Decimal = Field(gt=0, description="Siempre positivo; el signo lo da el tipo")

    @model_validator(mode="after")
    def _manual(self):
        if self.tipo in (TipoMovimientoCaja.COBRO, TipoMovimientoCaja.ANULACION_COBRO):
            raise ValueError("Los cobros se registran desde la factura")
        return self


class CerrarCajaIn(BaseModel):
    saldo_contado: Decimal = Field(ge=0)
    observaciones: str | None = None


class MovimientoCajaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha: datetime
    tipo: str
    concepto: str
    importe: Decimal
    cobro_id: int | None


class SesionCajaResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    abierta_en: datetime
    saldo_inicial: Decimal
    cerrada_en: datetime | None
    saldo_teorico: Decimal | None
    saldo_contado: Decimal | None
    descuadre: Decimal | None
    saldo_actual: Decimal
    observaciones: str | None


class SesionCajaRead(SesionCajaResumen):
    movimientos: list[MovimientoCajaRead]
    resumen_medios: dict[str, Decimal] = Field(
        default_factory=dict, description="Cobros del periodo de la sesión por medio de pago"
    )
