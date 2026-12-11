from typing import Any

from sqlalchemy.orm import Session

from app.models import Auditoria, Usuario


def registrar(
    db: Session,
    usuario: Usuario | None,
    entidad: str,
    entidad_id: int,
    accion: str,
    datos: dict[str, Any] | None = None,
) -> None:
    db.add(
        Auditoria(
            usuario_id=usuario.id if usuario else None,
            entidad=entidad,
            entidad_id=entidad_id,
            accion=accion,
            datos=datos,
        )
    )
