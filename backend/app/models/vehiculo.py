from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.cliente import Cliente


class Vehiculo(TimestampMixin, Base):
    __tablename__ = "vehiculos"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int | None] = mapped_column(
        ForeignKey("clientes.id", ondelete="SET NULL"), index=True
    )
    # Matrícula normalizada: mayúsculas, sin espacios ni guiones
    matricula: Mapped[str] = mapped_column(String(15), unique=True)
    marca: Mapped[str | None] = mapped_column(String(60))
    modelo: Mapped[str | None] = mapped_column(String(80))
    bastidor: Mapped[str | None] = mapped_column(String(17))
    anio: Mapped[int | None] = mapped_column(SmallInteger)
    notas: Mapped[str | None] = mapped_column(Text)

    cliente: Mapped["Cliente | None"] = relationship(back_populates="vehiculos")
