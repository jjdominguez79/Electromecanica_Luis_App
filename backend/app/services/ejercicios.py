"""Reglas de apertura de ejercicios y disponibilidad de series."""

from datetime import date

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import Ejercicio


def exigir_abierto(db: Session, fecha: date) -> Ejercicio:
    ejercicio = db.get(Ejercicio, fecha.year)
    if ejercicio is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"El ejercicio {fecha.year} no está abierto. Ábrelo en Ejercicios y series antes de facturar",
        )
    if ejercicio.estado != "abierto":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"El ejercicio {fecha.year} está cerrado y no admite nuevas facturas",
        )
    return ejercicio
