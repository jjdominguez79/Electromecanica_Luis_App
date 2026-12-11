"""Cómputo de días hábiles.

De momento solo se excluyen sábados y domingos. Los festivos nacionales,
autonómicos y locales se añadirán como tabla configurable.
"""

from datetime import date, datetime, timedelta


def es_habil(d: date) -> bool:
    return d.weekday() < 5


def sumar_dias_habiles(desde: date, dias: int) -> date:
    d = desde
    restantes = dias
    while restantes > 0:
        d += timedelta(days=1)
        if es_habil(d):
            restantes -= 1
    return d


def dias_habiles_entre(desde: date, hasta: date) -> int:
    """Días hábiles transcurridos después de `desde` y hasta `hasta` inclusive."""
    if hasta <= desde:
        return 0
    n = 0
    d = desde
    while d < hasta:
        d += timedelta(days=1)
        if es_habil(d):
            n += 1
    return n


def a_fecha(v: date | datetime) -> date:
    return v.date() if isinstance(v, datetime) else v
