from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    LargeBinary,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class Usuario(TimestampMixin, Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint("rol IN ('admin', 'empleado')", name="ck_usuarios_rol"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    nombre: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(200))
    rol: Mapped[str] = mapped_column(String(20))
    activo: Mapped[bool] = mapped_column(Boolean, server_default=true())

    empleado: Mapped["Empleado | None"] = relationship(back_populates="usuario")


class Empleado(TimestampMixin, Base):
    """Personal del taller. Un mecánico puede no tener usuario de la aplicación."""

    __tablename__ = "empleados"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    categoria: Mapped[str | None] = mapped_column(String(60))  # oficial 1ª, electricista...
    coste_hora: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    activo: Mapped[bool] = mapped_column(Boolean, server_default=true())
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), unique=True
    )

    usuario: Mapped["Usuario | None"] = relationship(back_populates="empleado")


class ConfiguracionTaller(TimestampMixin, Base):
    """Datos del taller que aparecen en los documentos. Una sola fila (id = 1)."""

    __tablename__ = "configuracion_taller"

    id: Mapped[int] = mapped_column(primary_key=True)
    razon_social: Mapped[str] = mapped_column(String(200), server_default="")
    nombre_comercial: Mapped[str | None] = mapped_column(String(200))
    nif: Mapped[str] = mapped_column(String(20), server_default="")
    direccion: Mapped[str | None] = mapped_column(String(250))
    codigo_postal: Mapped[str | None] = mapped_column(String(10))
    poblacion: Mapped[str | None] = mapped_column(String(100))
    provincia: Mapped[str | None] = mapped_column(String(100))
    telefono: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(150))
    # Nº de registro de establecimientos industriales / especialidades del taller
    registro_industrial: Mapped[str | None] = mapped_column(String(60))
    especialidades: Mapped[str | None] = mapped_column(String(200))
    precio_hora: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default="45")
    tipo_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="21")
    validez_presupuesto_dias: Mapped[int] = mapped_column(SmallInteger, server_default="12")
    garantia_meses: Mapped[int] = mapped_column(SmallInteger, server_default="3")
    garantia_km: Mapped[int] = mapped_column(Integer, server_default="2000")
    texto_rgpd: Mapped[str | None] = mapped_column(Text)
    pie_documentos: Mapped[str | None] = mapped_column(Text)

    # Titular y fiscalidad. Una instalación por empresa; si el titular cambia (de
    # autónomo a sociedad) se actualizan estos datos y las facturas nuevas usan series
    # nuevas, mientras las emitidas conservan la copia de los datos de entonces.
    forma_juridica: Mapped[str] = mapped_column(String(20), server_default="autonomo")
    regimen_iva: Mapped[str] = mapped_column(String(20), server_default="general")
    tributacion_renta: Mapped[str] = mapped_column(String(30), server_default="irpf_directa")
    comunidad_autonoma: Mapped[str | None] = mapped_column(String(60))
    # Verifactu (RD 1007/2023): desactivado hasta que se configure el certificado
    verifactu_activo: Mapped[bool] = mapped_column(Boolean, server_default=false())
    verifactu_entorno: Mapped[str] = mapped_column(String(12), server_default="pruebas")
    # Una vez se remite a la AEAT hay que seguir hasta el 31/12 de ese año: la baja
    # solicitada a mitad de ejercicio queda programada para esa fecha.
    verifactu_fin: Mapped[date | None] = mapped_column(Date)
    # Certificado electrónico (PKCS#12) del titular o de su representante, cifrado
    verifactu_certificado: Mapped[bytes | None] = mapped_column(LargeBinary)
    verifactu_certificado_clave: Mapped[bytes | None] = mapped_column(LargeBinary)
    verifactu_certificado_titular: Mapped[str | None] = mapped_column(String(200))
    verifactu_certificado_nif: Mapped[str | None] = mapped_column(String(20))
    verifactu_certificado_caduca: Mapped[date | None] = mapped_column(Date)
    # El productor del sistema informático es fijo (app.verifactu.PRODUCTOR_*)
    sif_numero_instalacion: Mapped[str] = mapped_column(String(100), server_default="1")
    programa_contable: Mapped[str] = mapped_column(String(20), server_default="a3")

    @property
    def verifactu_tiene_certificado(self) -> bool:
        return self.verifactu_certificado is not None


class Ejercicio(Base):
    """Ejercicio fiscal que debe abrirse expresamente antes de facturar."""

    __tablename__ = "ejercicios"
    __table_args__ = (
        CheckConstraint("estado IN ('abierto', 'cerrado')", name="ck_ejercicios_estado"),
    )

    anio: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    estado: Mapped[str] = mapped_column(String(10), server_default="abierto")
    abierto_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    abierto_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
    cerrado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cerrado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))


class Serie(Base):
    """Contador de numeración por tipo de documento, código de serie y ejercicio.

    Las facturas exigen numeración correlativa por serie (RD 1619/2012, art. 6);
    resguardos, presupuestos y órdenes usan el mismo mecanismo.
    """

    __tablename__ = "series"
    __table_args__ = (
        UniqueConstraint("tipo_documento", "codigo", "ejercicio", name="uq_series_tipo_codigo_ejercicio"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo_documento: Mapped[str] = mapped_column(String(30))
    codigo: Mapped[str] = mapped_column(String(10))
    ejercicio: Mapped[int] = mapped_column(SmallInteger)
    ultimo_numero: Mapped[int] = mapped_column(Integer, server_default="0")
    descripcion: Mapped[str | None] = mapped_column(String(100))
    activa: Mapped[bool] = mapped_column(Boolean, server_default=true())


class Festivo(Base):
    """Días inhábiles para el cómputo de plazos (validez de presupuestos, estancia)."""

    __tablename__ = "festivos"

    id: Mapped[int] = mapped_column(primary_key=True)
    fecha: Mapped[date] = mapped_column(Date, unique=True)
    descripcion: Mapped[str] = mapped_column(String(120))
    ambito: Mapped[str] = mapped_column(String(15))  # nacional | autonomico | local


class Auditoria(Base):
    """Registro de quién hizo qué y cuándo sobre los documentos."""

    __tablename__ = "auditoria"

    id: Mapped[int] = mapped_column(primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
    entidad: Mapped[str] = mapped_column(String(40))
    entidad_id: Mapped[int] = mapped_column(Integer)
    accion: Mapped[str] = mapped_column(String(40))
    datos: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
