from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def normalizar_nif(v: str | None) -> str | None:
    """' b-12345678 ' -> 'B12345678'; cadena vacía -> None."""
    if v is None:
        return None
    v = v.replace(" ", "").replace("-", "").upper()
    return v or None


class ClienteBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    nif: str | None = Field(default=None, max_length=20)
    direccion: str | None = Field(default=None, max_length=250)
    codigo_postal: str | None = Field(default=None, max_length=10)
    poblacion: str | None = Field(default=None, max_length=100)
    provincia: str | None = Field(default=None, max_length=100)
    telefono: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=150)
    notas: str | None = None
    activo: bool = True

    @field_validator("nif")
    @classmethod
    def _nif(cls, v: str | None) -> str | None:
        return normalizar_nif(v)


class ClienteCreate(ClienteBase):
    pass


class ClienteUpdate(BaseModel):
    """Actualización parcial: solo se modifican los campos enviados."""

    nombre: str | None = Field(default=None, min_length=1, max_length=200)
    nif: str | None = Field(default=None, max_length=20)
    direccion: str | None = None
    codigo_postal: str | None = None
    poblacion: str | None = None
    provincia: str | None = None
    telefono: str | None = None
    email: str | None = None
    notas: str | None = None
    activo: bool | None = None

    @field_validator("nif")
    @classmethod
    def _nif(cls, v: str | None) -> str | None:
        return normalizar_nif(v)


class ClienteRead(ClienteBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    creado_en: datetime
    actualizado_en: datetime
