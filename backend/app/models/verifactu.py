"""Registros de facturación del sistema Verifactu (RD 1007/2023 y Orden HAC/1177/2024).

Cada registro se genera en la misma transacción que la factura, queda encadenado
con el anterior mediante su huella (SHA-256) y no se modifica nunca: si la AEAT lo
rechaza se genera un registro nuevo de subsanación.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.factura import Factura


class RegistroFacturacion(Base):
    __tablename__ = "verifactu_registros"

    id: Mapped[int] = mapped_column(primary_key=True)
    factura_id: Mapped[int] = mapped_column(ForeignKey("facturas.id", ondelete="RESTRICT"), index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # alta | anulacion
    subsanacion: Mapped[bool] = mapped_column(Boolean, server_default=false())
    rechazo_previo: Mapped[bool] = mapped_column(Boolean, server_default=false())

    # Datos que intervienen en la huella, guardados tal y como se calcularon
    id_emisor: Mapped[str] = mapped_column(String(20))
    num_serie: Mapped[str] = mapped_column(String(60))
    fecha_expedicion: Mapped[date] = mapped_column(Date)
    tipo_factura: Mapped[str | None] = mapped_column(String(2))
    cuota_total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    importe_total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    fecha_hora_huso: Mapped[str] = mapped_column(String(30))  # ISO 8601 con huso: 2027-01-04T10:15:00+01:00
    anterior_id: Mapped[int | None] = mapped_column(ForeignKey("verifactu_registros.id", ondelete="RESTRICT"), unique=True)
    huella_anterior: Mapped[str | None] = mapped_column(String(64))
    huella: Mapped[str] = mapped_column(String(64), unique=True)
    xml: Mapped[str] = mapped_column(Text)  # bloque RegistroAlta/RegistroAnulacion
    entorno: Mapped[str] = mapped_column(String(12))

    # Envío a la AEAT
    estado: Mapped[str] = mapped_column(String(25), server_default="pendiente", index=True)
    envio_id: Mapped[int | None] = mapped_column(ForeignKey("verifactu_envios.id", ondelete="SET NULL"))
    codigo_error: Mapped[int | None] = mapped_column(Integer)
    descripcion_error: Mapped[str | None] = mapped_column(Text)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    factura: Mapped["Factura"] = relationship(back_populates="registros")
    envio: Mapped["EnvioVerifactu | None"] = relationship()


class EnvioVerifactu(Base):
    """Cada llamada al servicio web de la AEAT, con su respuesta."""

    __tablename__ = "verifactu_envios"

    id: Mapped[int] = mapped_column(primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    entorno: Mapped[str] = mapped_column(String(12))
    num_registros: Mapped[int] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(25))  # Correcto | ParcialmenteCorrecto | Incorrecto | error
    csv: Mapped[str | None] = mapped_column(String(100))
    tiempo_espera: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)
    respuesta: Mapped[str | None] = mapped_column(Text)
