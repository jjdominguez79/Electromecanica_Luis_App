"""Ciclo de taller: recepción (resguardo de depósito), presupuestos y órdenes de reparación."""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.cliente import Cliente
    from app.models.sistema import Empleado
    from app.models.vehiculo import Vehiculo


class DatosDestinatarioMixin:
    """Copia de cliente y vehículo en el momento de emitir el documento."""

    nombre_cliente: Mapped[str] = mapped_column(String(200))
    nif_cliente: Mapped[str | None] = mapped_column(String(20))
    direccion_cliente: Mapped[str | None] = mapped_column(String(250))
    telefono_cliente: Mapped[str | None] = mapped_column(String(30))
    matricula: Mapped[str] = mapped_column(String(15), index=True)
    descripcion_vehiculo: Mapped[str | None] = mapped_column(String(200))


class Recepcion(DatosDestinatarioMixin, TimestampMixin, Base):
    """Entrada del vehículo en el taller. Genera el resguardo de depósito
    (RD 1457/1986, arts. 7 y 14.7)."""

    __tablename__ = "recepciones"
    __table_args__ = (UniqueConstraint("serie", "numero", name="uq_recepciones_serie_numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    serie: Mapped[str] = mapped_column(String(15))
    numero: Mapped[int] = mapped_column(Integer)
    fecha_entrada: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id", ondelete="RESTRICT"), index=True)
    vehiculo_id: Mapped[int] = mapped_column(ForeignKey("vehiculos.id", ondelete="RESTRICT"), index=True)
    estado: Mapped[str] = mapped_column(String(20), server_default="abierta")

    km: Mapped[int | None] = mapped_column(Integer)
    nivel_combustible: Mapped[str | None] = mapped_column(String(10))
    danos_observados: Mapped[str | None] = mapped_column(Text)
    objetos_en_vehiculo: Mapped[str | None] = mapped_column(Text)
    solicitud_cliente: Mapped[str] = mapped_column(Text)
    finalidad: Mapped[str] = mapped_column(String(20))  # presupuesto | reparacion
    fecha_prevista_entrega: Mapped[date | None] = mapped_column(Date)

    # Art. 9.5: piezas sustituidas a disposición del cliente salvo renuncia
    renuncia_piezas: Mapped[bool] = mapped_column(Boolean, server_default=false())
    # Art. 14.2: el usuario puede renunciar fehacientemente al presupuesto
    renuncia_presupuesto: Mapped[bool] = mapped_column(Boolean, server_default=false())
    autoriza_prueba: Mapped[bool] = mapped_column(Boolean, server_default=false())
    firmado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fecha_salida: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    observaciones: Mapped[str | None] = mapped_column(Text)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))

    cliente: Mapped["Cliente"] = relationship()
    vehiculo: Mapped["Vehiculo"] = relationship()
    presupuestos: Mapped[list["Presupuesto"]] = relationship(
        back_populates="recepcion", order_by="Presupuesto.id"
    )
    ordenes: Mapped[list["OrdenReparacion"]] = relationship(back_populates="recepcion")

    @property
    def codigo(self) -> str:
        return f"{self.serie}/{self.numero:05d}"


class TotalesMixin:
    base_imponible: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    cuota_iva: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")


class LineaMixin:
    orden: Mapped[int] = mapped_column(Integer, server_default="0")
    tipo_linea: Mapped[str] = mapped_column(String(20))
    codigo: Mapped[str | None] = mapped_column(String(50))
    descripcion: Mapped[str] = mapped_column(String(500))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(12, 3))  # horas si es mano de obra
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    descuento: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="0")
    tipo_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="21")
    importe: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # base de la línea, sin IVA


class Presupuesto(DatosDestinatarioMixin, TotalesMixin, TimestampMixin, Base):
    """Presupuesto escrito (RD 1457/1986, art. 14). Las ampliaciones por avería
    oculta (art. 14.6) son presupuestos de tipo 'ampliacion' ligados a la orden."""

    __tablename__ = "presupuestos"
    __table_args__ = (UniqueConstraint("serie", "numero", name="uq_presupuestos_serie_numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    serie: Mapped[str] = mapped_column(String(15))
    numero: Mapped[int] = mapped_column(Integer)
    tipo: Mapped[str] = mapped_column(String(20), server_default="inicial")
    estado: Mapped[str] = mapped_column(String(20), server_default="borrador")
    fecha: Mapped[date] = mapped_column(Date)
    valido_hasta: Mapped[date] = mapped_column(Date)
    fecha_prevista_entrega: Mapped[date | None] = mapped_column(Date)
    km: Mapped[int | None] = mapped_column(Integer)

    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id", ondelete="RESTRICT"), index=True)
    vehiculo_id: Mapped[int] = mapped_column(ForeignKey("vehiculos.id", ondelete="RESTRICT"), index=True)
    recepcion_id: Mapped[int | None] = mapped_column(
        ForeignKey("recepciones.id", ondelete="RESTRICT"), index=True
    )
    orden_id: Mapped[int | None] = mapped_column(
        ForeignKey("ordenes_reparacion.id", ondelete="RESTRICT", use_alter=True), index=True
    )

    observaciones: Mapped[str | None] = mapped_column(Text)
    # Comunicación al cliente (clave en ampliaciones: plazo máximo de 48 horas)
    comunicado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    canal_comunicacion: Mapped[str | None] = mapped_column(String(30))
    respondido_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))

    recepcion: Mapped["Recepcion | None"] = relationship(back_populates="presupuestos")
    lineas: Mapped[list["LineaPresupuesto"]] = relationship(
        back_populates="presupuesto", cascade="all, delete-orphan", order_by="LineaPresupuesto.orden"
    )

    @property
    def codigo(self) -> str:
        return f"{self.serie}/{self.numero:05d}"


class LineaPresupuesto(LineaMixin, Base):
    __tablename__ = "lineas_presupuesto"

    id: Mapped[int] = mapped_column(primary_key=True)
    presupuesto_id: Mapped[int] = mapped_column(
        ForeignKey("presupuestos.id", ondelete="CASCADE"), index=True
    )
    presupuesto: Mapped["Presupuesto"] = relationship(back_populates="lineas")


class OrdenReparacion(DatosDestinatarioMixin, TotalesMixin, TimestampMixin, Base):
    __tablename__ = "ordenes_reparacion"
    __table_args__ = (UniqueConstraint("serie", "numero", name="uq_ordenes_reparacion_serie_numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    serie: Mapped[str] = mapped_column(String(15))
    numero: Mapped[int] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(20), server_default="abierta")

    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id", ondelete="RESTRICT"), index=True)
    vehiculo_id: Mapped[int] = mapped_column(ForeignKey("vehiculos.id", ondelete="RESTRICT"), index=True)
    recepcion_id: Mapped[int | None] = mapped_column(
        ForeignKey("recepciones.id", ondelete="RESTRICT"), index=True
    )
    presupuesto_id: Mapped[int | None] = mapped_column(
        ForeignKey("presupuestos.id", ondelete="RESTRICT")
    )
    jefe_taller_id: Mapped[int | None] = mapped_column(ForeignKey("empleados.id", ondelete="SET NULL"))

    km_entrada: Mapped[int | None] = mapped_column(Integer)
    km_salida: Mapped[int | None] = mapped_column(Integer)
    trabajo_solicitado: Mapped[str | None] = mapped_column(Text)
    diagnostico: Mapped[str | None] = mapped_column(Text)
    observaciones: Mapped[str | None] = mapped_column(Text)
    fecha_apertura: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    fecha_prevista: Mapped[date | None] = mapped_column(Date)
    fecha_terminacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Aviso de recogida: a partir de 3 días hábiles puede cobrarse estancia (art. 15.2)
    fecha_aviso_recogida: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fecha_entrega: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    piezas_entregadas: Mapped[bool | None] = mapped_column(Boolean)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))

    recepcion: Mapped["Recepcion | None"] = relationship(back_populates="ordenes")
    presupuesto: Mapped["Presupuesto | None"] = relationship(foreign_keys=[presupuesto_id])
    ampliaciones: Mapped[list["Presupuesto"]] = relationship(
        foreign_keys="Presupuesto.orden_id", order_by="Presupuesto.id", viewonly=True
    )
    lineas: Mapped[list["LineaOrden"]] = relationship(
        back_populates="orden_rel", cascade="all, delete-orphan", order_by="LineaOrden.orden"
    )
    tareas: Mapped[list["TareaOrden"]] = relationship(
        back_populates="orden_rel", cascade="all, delete-orphan", order_by="TareaOrden.id"
    )

    @property
    def codigo(self) -> str:
        return f"{self.serie}/{self.numero:05d}"


class LineaOrden(LineaMixin, Base):
    """Conceptos facturables de la orden: mano de obra, recambios y otros."""

    __tablename__ = "lineas_orden"

    id: Mapped[int] = mapped_column(primary_key=True)
    orden_id: Mapped[int] = mapped_column(
        ForeignKey("ordenes_reparacion.id", ondelete="CASCADE"), index=True
    )
    presupuesto_id: Mapped[int | None] = mapped_column(
        ForeignKey("presupuestos.id", ondelete="SET NULL")
    )
    orden_rel: Mapped["OrdenReparacion"] = relationship(back_populates="lineas")


class TareaOrden(Base):
    """Trabajo asignado a un mecánico dentro de una orden."""

    __tablename__ = "tareas_orden"

    id: Mapped[int] = mapped_column(primary_key=True)
    orden_id: Mapped[int] = mapped_column(
        ForeignKey("ordenes_reparacion.id", ondelete="CASCADE"), index=True
    )
    descripcion: Mapped[str] = mapped_column(String(500))
    horas_previstas: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    empleado_id: Mapped[int | None] = mapped_column(ForeignKey("empleados.id", ondelete="SET NULL"), index=True)
    estado: Mapped[str] = mapped_column(String(20), server_default="pendiente")
    observaciones: Mapped[str | None] = mapped_column(Text)

    orden_rel: Mapped["OrdenReparacion"] = relationship(back_populates="tareas")
    empleado: Mapped["Empleado | None"] = relationship()
    partes: Mapped[list["ParteTrabajo"]] = relationship(
        back_populates="tarea", cascade="all, delete-orphan", order_by="ParteTrabajo.inicio"
    )

    @property
    def horas_reales(self) -> Decimal:
        return sum((p.horas or Decimal(0) for p in self.partes), Decimal("0.00"))


class ParteTrabajo(Base):
    """Tiempo real trabajado por un mecánico en una tarea."""

    __tablename__ = "partes_trabajo"

    id: Mapped[int] = mapped_column(primary_key=True)
    tarea_id: Mapped[int] = mapped_column(ForeignKey("tareas_orden.id", ondelete="CASCADE"), index=True)
    empleado_id: Mapped[int] = mapped_column(ForeignKey("empleados.id", ondelete="RESTRICT"), index=True)
    inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notas: Mapped[str | None] = mapped_column(String(250))

    tarea: Mapped["TareaOrden"] = relationship(back_populates="partes")
    empleado: Mapped["Empleado"] = relationship()

    @property
    def horas(self) -> Decimal | None:
        if self.fin is None:
            return None
        return Decimal((self.fin - self.inicio).total_seconds() / 3600).quantize(Decimal("0.01"))
