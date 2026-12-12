from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import EntornoVerifactu, FormaJuridica, ProgramaContable, RegimenIva, Rol, TributacionRenta


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UsuarioBase(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    nombre: str = Field(min_length=1, max_length=120)
    rol: Rol
    activo: bool = True


class UsuarioCreate(UsuarioBase):
    password: str = Field(min_length=8, max_length=128)


class UsuarioUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=120)
    rol: Rol | None = None
    activo: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UsuarioRead(UsuarioBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    empleado_id: int | None = None


class EmpleadoBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    categoria: str | None = Field(default=None, max_length=60)
    coste_hora: Decimal | None = Field(default=None, ge=0)
    activo: bool = True
    usuario_id: int | None = None


class EmpleadoUpdate(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=120)
    categoria: str | None = None
    coste_hora: Decimal | None = Field(default=None, ge=0)
    activo: bool | None = None
    usuario_id: int | None = None


class EmpleadoRead(EmpleadoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ConfiguracionBase(BaseModel):
    razon_social: str = ""
    nombre_comercial: str | None = None
    nif: str = ""
    direccion: str | None = None
    codigo_postal: str | None = None
    poblacion: str | None = None
    provincia: str | None = None
    telefono: str | None = None
    email: str | None = None
    registro_industrial: str | None = None
    especialidades: str | None = None
    precio_hora: Decimal = Field(default=Decimal("45"), ge=0)
    tipo_iva: Decimal = Field(default=Decimal("21"), ge=0, le=100)
    validez_presupuesto_dias: int = Field(default=12, ge=12, description="Mínimo legal: 12 días hábiles")
    garantia_meses: int = Field(default=3, ge=3)
    garantia_km: int = Field(default=2000, ge=2000)
    texto_rgpd: str | None = None
    pie_documentos: str | None = None
    forma_juridica: FormaJuridica = FormaJuridica.AUTONOMO
    regimen_iva: RegimenIva = RegimenIva.GENERAL
    tributacion_renta: TributacionRenta = TributacionRenta.IRPF_DIRECTA
    comunidad_autonoma: str | None = None
    verifactu_activo: bool = False
    verifactu_entorno: EntornoVerifactu = EntornoVerifactu.PRUEBAS
    sif_productor_nombre: str | None = None
    sif_productor_nif: str | None = None
    sif_numero_instalacion: str = "1"
    programa_contable: ProgramaContable = ProgramaContable.A3


class ConfiguracionUpdate(BaseModel):
    razon_social: str | None = None
    nombre_comercial: str | None = None
    nif: str | None = None
    direccion: str | None = None
    codigo_postal: str | None = None
    poblacion: str | None = None
    provincia: str | None = None
    telefono: str | None = None
    email: str | None = None
    registro_industrial: str | None = None
    especialidades: str | None = None
    precio_hora: Decimal | None = Field(default=None, ge=0)
    tipo_iva: Decimal | None = Field(default=None, ge=0, le=100)
    validez_presupuesto_dias: int | None = Field(default=None, ge=12)
    garantia_meses: int | None = Field(default=None, ge=3)
    garantia_km: int | None = Field(default=None, ge=2000)
    texto_rgpd: str | None = None
    pie_documentos: str | None = None
    forma_juridica: FormaJuridica | None = None
    regimen_iva: RegimenIva | None = None
    tributacion_renta: TributacionRenta | None = None
    comunidad_autonoma: str | None = Field(default=None, max_length=60)
    verifactu_activo: bool | None = None
    verifactu_entorno: EntornoVerifactu | None = None
    sif_productor_nombre: str | None = Field(default=None, max_length=120)
    sif_productor_nif: str | None = Field(default=None, max_length=20)
    sif_numero_instalacion: str | None = Field(default=None, min_length=1, max_length=100)
    programa_contable: ProgramaContable | None = None


class ConfiguracionRead(ConfiguracionBase):
    model_config = ConfigDict(from_attributes=True)

    actualizado_en: datetime
    verifactu_fin: date | None = None
    verifactu_tiene_certificado: bool = False
    verifactu_certificado_titular: str | None = None
    verifactu_certificado_nif: str | None = None
    verifactu_certificado_caduca: date | None = None
