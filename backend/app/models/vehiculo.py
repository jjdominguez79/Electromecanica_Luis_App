from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Integer, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.cliente import Cliente


class Vehiculo(TimestampMixin, Base):
    __tablename__ = "vehiculos"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Titular actual. El histórico de titulares está en vehiculo_titulares.
    cliente_id: Mapped[int | None] = mapped_column(
        ForeignKey("clientes.id", ondelete="SET NULL"), index=True
    )
    # Matrícula normalizada: mayúsculas, sin espacios ni guiones
    matricula: Mapped[str] = mapped_column(String(15), unique=True)
    marca: Mapped[str | None] = mapped_column(String(60))
    modelo: Mapped[str | None] = mapped_column(String(80))
    version: Mapped[str | None] = mapped_column(String(80))
    motor: Mapped[str | None] = mapped_column(String(40))
    combustible: Mapped[str | None] = mapped_column(String(20))
    bastidor: Mapped[str | None] = mapped_column(String(17))
    anio: Mapped[int | None] = mapped_column(SmallInteger)
    fecha_matriculacion: Mapped[date | None] = mapped_column(Date)
    proxima_itv: Mapped[date | None] = mapped_column(Date)
    km_actuales: Mapped[int | None] = mapped_column(Integer)
    notas: Mapped[str | None] = mapped_column(Text)

    cliente: Mapped["Cliente | None"] = relationship(back_populates="vehiculos")
    titulares: Mapped[list["VehiculoTitular"]] = relationship(
        back_populates="vehiculo", cascade="all, delete-orphan", order_by="VehiculoTitular.desde"
    )
    lecturas_km: Mapped[list["LecturaKm"]] = relationship(
        back_populates="vehiculo", cascade="all, delete-orphan", order_by="LecturaKm.fecha"
    )


class VehiculoTitular(Base):
    __tablename__ = "vehiculo_titulares"

    id: Mapped[int] = mapped_column(primary_key=True)
    vehiculo_id: Mapped[int] = mapped_column(ForeignKey("vehiculos.id", ondelete="CASCADE"), index=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id", ondelete="RESTRICT"), index=True)
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date | None] = mapped_column(Date)

    vehiculo: Mapped["Vehiculo"] = relationship(back_populates="titulares")
    cliente: Mapped["Cliente"] = relationship()


class LecturaKm(Base):
    __tablename__ = "lecturas_km"

    id: Mapped[int] = mapped_column(primary_key=True)
    vehiculo_id: Mapped[int] = mapped_column(ForeignKey("vehiculos.id", ondelete="CASCADE"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    km: Mapped[int] = mapped_column(Integer)
    origen: Mapped[str] = mapped_column(String(20))  # recepcion, factura, manual

    vehiculo: Mapped["Vehiculo"] = relationship(back_populates="lecturas_km")
