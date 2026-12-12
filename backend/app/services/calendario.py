"""Cómputo de días hábiles.

Se excluyen sábados, domingos y los festivos de la tabla ``festivos`` (nacionales,
autonómicos y locales del municipio del taller), que se pasan como conjunto.
"""

from collections.abc import Collection
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

SIN_FESTIVOS: frozenset[date] = frozenset()


def es_habil(d: date, festivos: Collection[date] = SIN_FESTIVOS) -> bool:
    return d.weekday() < 5 and d not in festivos


def sumar_dias_habiles(desde: date, dias: int, festivos: Collection[date] = SIN_FESTIVOS) -> date:
    d = desde
    restantes = dias
    while restantes > 0:
        d += timedelta(days=1)
        if es_habil(d, festivos):
            restantes -= 1
    return d


def dias_habiles_entre(desde: date, hasta: date, festivos: Collection[date] = SIN_FESTIVOS) -> int:
    """Días hábiles transcurridos después de `desde` y hasta `hasta` inclusive."""
    if hasta <= desde:
        return 0
    n = 0
    d = desde
    while d < hasta:
        d += timedelta(days=1)
        if es_habil(d, festivos):
            n += 1
    return n


def a_fecha(v: date | datetime) -> date:
    return v.date() if isinstance(v, datetime) else v


def festivos(db: Session, desde: date | None = None) -> frozenset[date]:
    """Festivos desde una fecha (por defecto, desde hace un año)."""
    from app.models import Festivo

    desde = desde or date.today() - timedelta(days=366)
    return frozenset(db.scalars(select(Festivo.fecha).where(Festivo.fecha >= desde)))


# Calendarios oficiales precargables. Los dos festivos locales los fija cada
# ayuntamiento y se añaden a mano.
# Cantabria 2027: Resolución de la Consejería de Industria, Empleo, Innovación y
# Comercio publicada en el BOC (noviembre de 2026).
CALENDARIOS: dict[tuple[str, int], list[tuple[str, str, str]]] = {
    ("Cantabria", 2027): [
        ("2027-01-01", "Año Nuevo", "nacional"),
        ("2027-01-06", "Epifanía del Señor", "nacional"),
        ("2027-03-25", "Jueves Santo", "autonomico"),
        ("2027-03-26", "Viernes Santo", "nacional"),
        ("2027-05-01", "Fiesta del Trabajo", "nacional"),
        ("2027-07-28", "Día de las Instituciones de Cantabria", "autonomico"),
        ("2027-09-15", "La Bien Aparecida", "autonomico"),
        ("2027-10-12", "Fiesta Nacional de España", "nacional"),
        ("2027-11-01", "Todos los Santos", "nacional"),
        ("2027-12-06", "Día de la Constitución Española", "nacional"),
        ("2027-12-08", "Inmaculada Concepción", "nacional"),
        ("2027-12-25", "Natividad del Señor", "nacional"),
    ],
}
