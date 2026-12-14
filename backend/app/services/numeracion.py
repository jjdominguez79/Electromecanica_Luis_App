"""Numeración correlativa sin huecos por tipo de documento, serie y ejercicio.

Se bloquea la fila del contador (SELECT ... FOR UPDATE) dentro de la misma
transacción que crea el documento, de modo que dos puestos que emiten a la vez
no pueden obtener el mismo número y, si la transacción falla, el número no se consume.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Serie
from app.models.enums import TipoDocumento

SERIES_POR_DEFECTO: dict[TipoDocumento, str] = {
    TipoDocumento.RESGUARDO: "RD",
    TipoDocumento.PRESUPUESTO: "P",
    TipoDocumento.ORDEN: "OR",
    TipoDocumento.FACTURA: "F",
    TipoDocumento.FACTURA_SIMPLIFICADA: "FS",
    TipoDocumento.FACTURA_RECTIFICATIVA: "R",
}


def siguiente_numero(
    db: Session, tipo: TipoDocumento, fecha: date, codigo: str | None = None, *, crear: bool = True
) -> tuple[str, int]:
    """Devuelve (serie, número). La serie incluye el ejercicio: 'OR2026'."""
    codigo = codigo or SERIES_POR_DEFECTO[tipo]
    ejercicio = fecha.year
    if crear:
        db.execute(
            insert(Serie)
            .values(tipo_documento=tipo.value, codigo=codigo, ejercicio=ejercicio, ultimo_numero=0)
            .on_conflict_do_nothing(constraint="uq_series_tipo_codigo_ejercicio")
        )
    serie = db.scalars(
        select(Serie)
        .where(Serie.tipo_documento == tipo.value, Serie.codigo == codigo, Serie.ejercicio == ejercicio)
        .with_for_update()
    ).one_or_none()
    if serie is None:
        raise ValueError(f"La serie {codigo} no existe en el ejercicio {ejercicio}")
    if not serie.activa:
        raise ValueError(f"La serie {codigo} del ejercicio {ejercicio} está desactivada")
    serie.ultimo_numero += 1
    return f"{codigo}{ejercicio}", serie.ultimo_numero
