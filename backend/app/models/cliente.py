from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.factura import Factura
    from app.models.vehiculo import Vehiculo


class Cliente(TimestampMixin, Base):
    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200), index=True)
    # NIF/CIF opcional: los datos históricos no siempre lo traen
    nif: Mapped[str | None] = mapped_column(String(20), index=True)
    direccion: Mapped[str | None] = mapped_column(String(250))
    codigo_postal: Mapped[str | None] = mapped_column(String(10))
    poblacion: Mapped[str | None] = mapped_column(String(100))
    provincia: Mapped[str | None] = mapped_column(String(100))
    telefono: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(150))
    notas: Mapped[str | None] = mapped_column(Text)
    activo: Mapped[bool] = mapped_column(Boolean, server_default=true())

    vehiculos: Mapped[list["Vehiculo"]] = relationship(back_populates="cliente")
    facturas: Mapped[list["Factura"]] = relationship(back_populates="cliente")
