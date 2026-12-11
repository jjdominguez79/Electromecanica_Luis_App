import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


def normalizar_matricula(v: str) -> str:
    """'1234 abc' / '1234-ABC' -> '1234ABC'."""
    return re.sub(r"[\s\-]", "", v).upper()


class VehiculoBase(BaseModel):
    cliente_id: int | None = None
    matricula: str = Field(min_length=1, max_length=15)
    marca: str | None = Field(default=None, max_length=60)
    modelo: str | None = Field(default=None, max_length=80)
    bastidor: str | None = Field(default=None, max_length=17)
    anio: int | None = Field(default=None, ge=1900, le=2100)
    notas: str | None = None

    @field_validator("matricula")
    @classmethod
    def _matricula(cls, v: str) -> str:
        return normalizar_matricula(v)


class VehiculoCreate(VehiculoBase):
    pass


class VehiculoUpdate(BaseModel):
    cliente_id: int | None = None
    matricula: str | None = Field(default=None, min_length=1, max_length=15)
    marca: str | None = None
    modelo: str | None = None
    bastidor: str | None = None
    anio: int | None = Field(default=None, ge=1900, le=2100)
    notas: str | None = None

    @field_validator("matricula")
    @classmethod
    def _matricula(cls, v: str | None) -> str | None:
        return normalizar_matricula(v) if v is not None else None


class VehiculoRead(VehiculoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
