from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.cliente import Cliente
    from app.models.cobros import Cobro
    from app.models.vehiculo import Vehiculo
    from app.models.verifactu import RegistroFacturacion


class Factura(TimestampMixin, Base):
    """Factura emitida.

    Los datos del destinatario (nombre, NIF, dirección) y la matrícula se
    guardan como copia en el momento de emitir, porque la factura no debe
    cambiar si después se modifica la ficha del cliente.
    """

    __tablename__ = "facturas"
    __table_args__ = (UniqueConstraint("serie", "numero", name="uq_facturas_serie_numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    serie: Mapped[str] = mapped_column(String(15), server_default="A")
    numero: Mapped[int] = mapped_column(Integer)
    fecha: Mapped[date] = mapped_column(Date, index=True)
    ejercicio: Mapped[int | None] = mapped_column(
        ForeignKey("ejercicios.anio", ondelete="RESTRICT"), index=True
    )

    cliente_id: Mapped[int | None] = mapped_column(
        ForeignKey("clientes.id", ondelete="RESTRICT"), index=True
    )
    vehiculo_id: Mapped[int | None] = mapped_column(
        ForeignKey("vehiculos.id", ondelete="SET NULL"), index=True
    )

    nombre_cliente: Mapped[str] = mapped_column(String(200))
    nif_cliente: Mapped[str | None] = mapped_column(String(20))
    direccion_cliente: Mapped[str | None] = mapped_column(String(250))
    matricula: Mapped[str | None] = mapped_column(String(15), index=True)

    base_imponible: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    cuota_iva: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    # 'app' = emitida en la nueva aplicación; 'legacy' = migrada desde Access
    origen: Mapped[str] = mapped_column(String(10), server_default="app")
    tipo: Mapped[str] = mapped_column(String(20), server_default="ordinaria")
    estado: Mapped[str] = mapped_column(String(20), server_default="emitida")
    factura_rectificada_id: Mapped[int | None] = mapped_column(
        ForeignKey("facturas.id", ondelete="RESTRICT")
    )
    motivo_rectificacion: Mapped[str | None] = mapped_column(String(250))
    orden_reparacion_id: Mapped[int | None] = mapped_column(
        ForeignKey("ordenes_reparacion.id", ondelete="RESTRICT"), index=True
    )

    # Facturación (RD 1619/2012) y Verifactu
    fecha_operacion: Mapped[date | None] = mapped_column(Date)  # solo si difiere de la de expedición
    descripcion_operacion: Mapped[str | None] = mapped_column(String(500))
    causa_rectificacion: Mapped[str | None] = mapped_column(String(2))  # R1..R5
    tipo_rectificativa: Mapped[str | None] = mapped_column(String(1))  # I = por diferencias
    emitida_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))

    # Cobro
    forma_pago: Mapped[str | None] = mapped_column(String(20))
    fecha_vencimiento: Mapped[date | None] = mapped_column(Date)
    importe_cobrado: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")

    cliente: Mapped["Cliente | None"] = relationship(back_populates="facturas")
    vehiculo: Mapped["Vehiculo | None"] = relationship()
    lineas: Mapped[list["LineaFactura"]] = relationship(
        back_populates="factura",
        cascade="all, delete-orphan",
        order_by="LineaFactura.orden",
    )
    factura_rectificada: Mapped["Factura | None"] = relationship(remote_side="Factura.id")
    cobros: Mapped[list["Cobro"]] = relationship(back_populates="factura", order_by="Cobro.id")
    registros: Mapped[list["RegistroFacturacion"]] = relationship(
        back_populates="factura", order_by="RegistroFacturacion.id"
    )

    @property
    def codigo(self) -> str:
        """Número completo de la factura (NumSerieFactura en Verifactu): 'F2026/00001'.
        Las históricas conservan su número original."""
        if self.origen == "legacy":
            return f"{self.serie}/{self.numero}"
        return f"{self.serie}/{self.numero:05d}"

    @property
    def pendiente(self) -> Decimal:
        if self.origen == "legacy":
            return Decimal("0.00")
        return Decimal(self.total) - Decimal(self.importe_cobrado or 0)

    @property
    def estado_cobro(self) -> str:
        if self.origen == "legacy":
            return "no_aplica"
        if self.pendiente == 0:
            return "cobrada"
        return "parcial" if self.importe_cobrado else "pendiente"

    @property
    def estado_verifactu(self) -> str | None:
        r = self.registro_vigente
        return r.estado if r else None

    @property
    def registro_vigente(self) -> "RegistroFacturacion | None":
        """Último registro de alta de la factura (el que vale ante la AEAT)."""
        altas = [r for r in self.registros if r.tipo == "alta"]
        return altas[-1] if altas else None


class LineaFactura(Base):
    __tablename__ = "lineas_factura"

    id: Mapped[int] = mapped_column(primary_key=True)
    factura_id: Mapped[int] = mapped_column(
        ForeignKey("facturas.id", ondelete="CASCADE"), index=True
    )
    orden: Mapped[int] = mapped_column(Integer, server_default="0")
    codigo: Mapped[str | None] = mapped_column(String(50))
    descripcion: Mapped[str] = mapped_column(String(500))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    tipo_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="21")
    tipo_linea: Mapped[str] = mapped_column(String(20), server_default="otros")
    descuento: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="0")
    importe: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    factura: Mapped["Factura"] = relationship(back_populates="lineas")
