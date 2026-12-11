"""Cálculo de importes de líneas y totales con redondeo comercial a céntimos.

La cuota de IVA se calcula sobre la suma de bases de cada tipo impositivo
(no línea a línea), que es como debe aparecer en la factura.
"""

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

CENT = Decimal("0.01")


def redondear(v: Decimal) -> Decimal:
    return v.quantize(CENT, rounding=ROUND_HALF_UP)


def importe_linea(cantidad: Decimal, precio: Decimal, descuento: Decimal = Decimal(0)) -> Decimal:
    return redondear(cantidad * precio * (Decimal(100) - descuento) / Decimal(100))


class LineaConImporte(Protocol):
    importe: Decimal
    tipo_iva: Decimal


def desglose_iva(lineas: list[LineaConImporte]) -> list[dict[str, Decimal]]:
    bases: dict[Decimal, Decimal] = defaultdict(Decimal)
    for linea in lineas:
        bases[Decimal(linea.tipo_iva)] += Decimal(linea.importe)
    return [
        {"tipo_iva": tipo, "base": redondear(base), "cuota": redondear(base * tipo / 100)}
        for tipo, base in sorted(bases.items())
    ]


def totales(lineas: list[LineaConImporte]) -> tuple[Decimal, Decimal, Decimal]:
    desglose = desglose_iva(lineas)
    base = sum((d["base"] for d in desglose), Decimal("0.00"))
    cuota = sum((d["cuota"] for d in desglose), Decimal("0.00"))
    return base, cuota, base + cuota
