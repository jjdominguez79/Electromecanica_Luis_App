"""Huella (hash) de los registros de facturación.

Según el documento de la AEAT «Detalle de las especificaciones técnicas para la
generación de la huella o hash de los registros de facturación»: campos en orden
fijo como ``nombre=valor`` unidos por ``&``, sin espacios al principio ni al final
de cada valor, SHA-256 sobre la cadena en UTF-8 y resultado en hexadecimal en
mayúsculas. En el primer registro de la cadena la huella anterior va vacía.
"""

import hashlib
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal


def importe(v: Decimal | int | str) -> str:
    """Importe con dos decimales y punto: el mismo texto va al XML y a la huella."""
    return format(Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def fecha(v: date) -> str:
    return v.strftime("%d-%m-%Y")


def fecha_hora_huso(v: datetime) -> str:
    """ISO 8601 con huso y sin fracciones: 2027-01-04T10:15:00+01:00."""
    if v.tzinfo is None:
        raise ValueError("La fecha y hora de generación necesita zona horaria")
    return v.replace(microsecond=0).isoformat()


def _cadena(pares: list[tuple[str, str | None]]) -> str:
    return "&".join(f"{k}={(v or '').strip()}" for k, v in pares)


def cadena_alta(
    id_emisor: str,
    num_serie: str,
    fecha_expedicion: str,
    tipo_factura: str,
    cuota_total: str,
    importe_total: str,
    huella_anterior: str | None,
    fecha_hora: str,
) -> str:
    return _cadena(
        [
            ("IDEmisorFactura", id_emisor),
            ("NumSerieFactura", num_serie),
            ("FechaExpedicionFactura", fecha_expedicion),
            ("TipoFactura", tipo_factura),
            ("CuotaTotal", cuota_total),
            ("ImporteTotal", importe_total),
            ("Huella", huella_anterior),
            ("FechaHoraHusoGenRegistro", fecha_hora),
        ]
    )


def cadena_anulacion(
    id_emisor: str, num_serie: str, fecha_expedicion: str, huella_anterior: str | None, fecha_hora: str
) -> str:
    return _cadena(
        [
            ("IDEmisorFacturaAnulada", id_emisor),
            ("NumSerieFacturaAnulada", num_serie),
            ("FechaExpedicionFacturaAnulada", fecha_expedicion),
            ("Huella", huella_anterior),
            ("FechaHoraHusoGenRegistro", fecha_hora),
        ]
    )


def sha256(cadena: str) -> str:
    return hashlib.sha256(cadena.encode("utf-8")).hexdigest().upper()
