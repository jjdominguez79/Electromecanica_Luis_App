from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, SmallInteger, String, Text, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.factura import Factura
    from app.models.sistema import Usuario
    from app.models.vehiculo import Vehiculo


class Cliente(TimestampMixin, Base):
    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200), index=True)
    # NIF/CIF opcional: los datos históricos no siempre lo traen
    nif: Mapped[str | None] = mapped_column(String(20), index=True)
    tipo: Mapped[str] = mapped_column(String(20), server_default="particular")
    direccion: Mapped[str | None] = mapped_column(String(250))
    codigo_postal: Mapped[str | None] = mapped_column(String(10))
    poblacion: Mapped[str | None] = mapped_column(String(100))
    provincia: Mapped[str | None] = mapped_column(String(100))
    telefono: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(150))
    forma_pago: Mapped[str | None] = mapped_column(String(40))
    dias_pago: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    notas: Mapped[str | None] = mapped_column(Text)
    activo: Mapped[bool] = mapped_column(Boolean, server_default=true())

    vehiculos: Mapped[list["Vehiculo"]] = relationship(back_populates="cliente")
    facturas: Mapped[list["Factura"]] = relationship(back_populates="cliente")
    consentimientos: Mapped[list["Consentimiento"]] = relationship(
        back_populates="cliente", cascade="all, delete-orphan", order_by="Consentimiento.fecha"
    )
    comunicaciones: Mapped[list["ComunicacionCliente"]] = relationship(
        back_populates="cliente", cascade="all, delete-orphan", order_by="ComunicacionCliente.fecha"
    )


class Consentimiento(Base):
    """Consentimientos RGPD/LSSI. Se añaden registros; la revocación es un registro nuevo
    con otorgado = False, de modo que queda la trazabilidad completa."""

    __tablename__ = "consentimientos"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id", ondelete="CASCADE"), index=True)
    finalidad: Mapped[str] = mapped_column(String(40))  # p. ej. comunicaciones_comerciales
    otorgado: Mapped[bool] = mapped_column(Boolean)
    canal: Mapped[str | None] = mapped_column(String(30))  # papel, tableta, email...
    texto: Mapped[str | None] = mapped_column(Text)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    cliente: Mapped["Cliente"] = relationship(back_populates="consentimientos")


class ComunicacionCliente(Base):
    """Intento de contacto iniciado desde la ficha del cliente.

    El envío lo realiza la aplicación de correo o WhatsApp del equipo. Aquí se
    conserva quién lo inició, cuándo, por qué canal y el contenido preparado.
    """

    __tablename__ = "cliente_comunicaciones"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("clientes.id", ondelete="CASCADE"), index=True
    )
    canal: Mapped[str] = mapped_column(String(20))
    destinatario: Mapped[str] = mapped_column(String(150))
    asunto: Mapped[str | None] = mapped_column(String(200))
    mensaje: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(20), server_default="iniciada")
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL")
    )

    cliente: Mapped["Cliente"] = relationship(back_populates="comunicaciones")
    usuario: Mapped["Usuario | None"] = relationship()
