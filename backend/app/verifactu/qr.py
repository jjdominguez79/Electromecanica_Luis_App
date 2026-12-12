"""Código QR tributario de la factura (Orden HAC/1177/2024, art. 21 y especificaciones
técnicas del QR de la AEAT): URL de cotejo con NIF del emisor, número y serie,
fecha de expedición e importe total; nivel de corrección M; entre 30 y 40 mm."""

from datetime import date
from decimal import Decimal
from urllib.parse import urlencode

from app.models.enums import EntornoVerifactu
from app.verifactu.huella import fecha, importe

BASES = {
    EntornoVerifactu.PRUEBAS: "https://prewww2.aeat.es/wlpl/TIKE-CONT/ValidarQR",
    EntornoVerifactu.PRODUCCION: "https://www2.agenciatributaria.gob.es/wlpl/TIKE-CONT/ValidarQR",
}
TEXTO_SUPERIOR = "QR tributario:"
LEYENDA = "VERI*FACTU"


def url_cotejo(nif: str, num_serie: str, fecha_expedicion: date, total: Decimal, entorno: str) -> str:
    params = {"nif": nif, "numserie": num_serie, "fecha": fecha(fecha_expedicion), "importe": importe(total)}
    return f"{BASES[EntornoVerifactu(entorno)]}?{urlencode(params)}"
