"""Llamada al servicio web SOAP de la AEAT (VerifactuSOAP)."""

import ssl
import urllib.error
import urllib.request

from app.models.enums import EntornoVerifactu

# Certificado de persona física o de representante (para certificados de sello serían www10/prewww10)
ENDPOINTS = {
    EntornoVerifactu.PRUEBAS: "https://prewww1.aeat.es/wlpl/TIKE-CONT/ws/SistemaFacturacion/VerifactuSOAP",
    EntornoVerifactu.PRODUCCION: "https://www1.agenciatributaria.gob.es/wlpl/TIKE-CONT/ws/SistemaFacturacion/VerifactuSOAP",
}


class ErrorConexion(Exception):
    """No se pudo hablar con la AEAT: el registro sigue pendiente y se reintenta."""


def enviar(entorno: str, sobre: bytes, contexto: ssl.SSLContext, timeout: float = 60) -> bytes:
    peticion = urllib.request.Request(
        ENDPOINTS[EntornoVerifactu(entorno)],
        data=sobre,
        headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '""'},
        method="POST",
    )
    try:
        with urllib.request.urlopen(peticion, timeout=timeout, context=contexto) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        cuerpo = e.read()
        if cuerpo and b"Envelope" in cuerpo:  # un SOAP Fault llega con HTTP 500
            return cuerpo
        raise ErrorConexion(f"La AEAT respondió HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErrorConexion(f"No se pudo conectar con la AEAT: {e}") from e
