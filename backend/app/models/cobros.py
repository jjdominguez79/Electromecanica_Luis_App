"""Cobros de facturas y caja (arqueo diario del efectivo)."""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Numeric, String, Text, false, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.factura import Factura


class Cobro(Base):
    """Cobro (o devolución, con importe negativo) de una factura.

    No se borra: un cobro erróneo se anula y queda la traza. Los cobros en
    efectivo generan un movimiento en la caja abierta.
    """

    __tablename__ = "cobros"

    id: Mapped[int] = mapped_column(primary_key=True)
    factura_id: Mapped[int] = mapped_column(ForeignKey("facturas.id", ondelete="RESTRICT"), index=True)
    fecha: Mapped[date] = mapped_column(Date, index=True)
    importe: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    medio: Mapped[str] = mapped_column(String(20))
    referencia: Mapped[str | None] = mapped_column(String(100))
    notas: Mapped[str | None] = mapped_column(String(250))
    anulado: Mapped[bool] = mapped_column(Boolean, server_default=false())
    anulado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sesion_caja_id: Mapped[int | None] = mapped_column(
        ForeignKey("caja_sesiones.id", ondelete="RESTRICT"), index=True
    )
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    factura: Mapped["Factura"] = relationship(back_populates="cobros")


class SesionCaja(Base):
    """Apertura y cierre de caja con arqueo. Solo puede haber una abierta."""

    __tablename__ = "caja_sesiones"
    __table_args__ = (
        Index(
            "uq_caja_sesiones_una_abierta",
            text("(cerrada_en IS NULL)"),
            unique=True,
            postgresql_where=text("cerrada_en IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    abierta_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    saldo_inicial: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    usuario_apertura_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
    cerrada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    saldo_teorico: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    saldo_contado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    descuadre: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    usuario_cierre_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
    observaciones: Mapped[str | None] = mapped_column(Text)

    movimientos: Mapped[list["MovimientoCaja"]] = relationship(
        back_populates="sesion", order_by="MovimientoCaja.id"
    )

    @property
    def abierta(self) -> bool:
        return self.cerrada_en is None

    @property
    def saldo_actual(self) -> Decimal:
        return Decimal(self.saldo_inicial) + sum((Decimal(m.importe) for m in self.movimientos), Decimal("0.00"))


class MovimientoCaja(Base):
    """Entrada (+) o salida (−) de efectivo. Los cobros en efectivo se anotan solos."""

    __tablename__ = "caja_movimientos"

    id: Mapped[int] = mapped_column(primary_key=True)
    sesion_id: Mapped[int] = mapped_column(ForeignKey("caja_sesiones.id", ondelete="RESTRICT"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    tipo: Mapped[str] = mapped_column(String(20))
    concepto: Mapped[str] = mapped_column(String(250))
    importe: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    cobro_id: Mapped[int | None] = mapped_column(ForeignKey("cobros.id", ondelete="RESTRICT"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))

    sesion: Mapped["SesionCaja"] = relationship(back_populates="movimientos")
