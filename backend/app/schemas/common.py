from pydantic import BaseModel


class Page[T](BaseModel):
    """Respuesta paginada genérica."""

    items: list[T]
    total: int
    limit: int
    offset: int
