"""Certificado electrónico para remitir a la AEAT.

Se admite el certificado del titular (persona física, o de representante de la
sociedad) o el de un tercero que actúe en su nombre (apoderado en el registro de
apoderamientos de la AEAT o colaborador social). El fichero PKCS#12 y su contraseña
se guardan cifrados en la base de datos con una clave derivada de SECRET_KEY: si
esa clave cambia hay que volver a subir el certificado.
"""

import base64
import hashlib
import os
import ssl
import tempfile
from dataclasses import dataclass
from datetime import date

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, pkcs12
from cryptography.x509.oid import NameOID

from app.core.config import settings
from app.services import nif as nifs


class CertificadoNoValido(ValueError):
    pass


@dataclass
class InfoCertificado:
    titular: str  # persona o entidad que figura en el certificado
    nif: str  # NIF de la entidad (sociedad) o de la persona física
    caduca: date


def _fernet() -> Fernet:
    clave = hashlib.sha256((settings.secret_key + "|verifactu").encode()).digest()
    return Fernet(base64.urlsafe_b64encode(clave))


def cifrar(datos: bytes) -> bytes:
    return _fernet().encrypt(datos)


def descifrar(datos: bytes) -> bytes:
    try:
        return _fernet().decrypt(datos)
    except InvalidToken as e:
        raise CertificadoNoValido(
            "No se puede descifrar el certificado guardado (¿ha cambiado SECRET_KEY?). Vuelve a subirlo."
        ) from e


def _cargar(p12: bytes, clave: str):
    try:
        key, cert, extra = pkcs12.load_key_and_certificates(p12, clave.encode() if clave else None)
    except ValueError as e:
        raise CertificadoNoValido("El fichero no es un certificado PKCS#12 (.p12/.pfx) o la contraseña no es correcta") from e
    if key is None or cert is None:
        raise CertificadoNoValido("El fichero no contiene la clave privada y el certificado")
    return key, cert, extra or []


def _atributo(nombre, oid) -> str | None:
    valores = nombre.get_attributes_for_oid(oid)
    return valores[0].value if valores else None


def leer(p12: bytes, clave: str) -> InfoCertificado:
    _, cert, _ = _cargar(p12, clave)
    sujeto = cert.subject
    # Certificados de representante de persona jurídica: organizationIdentifier = VATES-B12345678
    org_id = _atributo(sujeto, NameOID.ORGANIZATION_IDENTIFIER)
    serial = _atributo(sujeto, NameOID.SERIAL_NUMBER)
    if org_id:
        nif = org_id.removeprefix("VATES-")
        titular = _atributo(sujeto, NameOID.ORGANIZATION_NAME) or _atributo(sujeto, NameOID.COMMON_NAME) or ""
    else:
        nif = (serial or "").removeprefix("IDCES-")
        nombre = _atributo(sujeto, NameOID.GIVEN_NAME), _atributo(sujeto, NameOID.SURNAME)
        titular = " ".join(p for p in nombre if p) or _atributo(sujeto, NameOID.COMMON_NAME) or ""
    nif = nifs.normalizar(nif) or ""
    if not nifs.es_valido(nif):
        raise CertificadoNoValido("No se encuentra un NIF español válido en el certificado")
    caduca = cert.not_valid_after_utc.date()
    if caduca < date.today():
        raise CertificadoNoValido(f"El certificado caducó el {caduca:%d/%m/%Y}")
    return InfoCertificado(titular=str(titular).strip(), nif=nif, caduca=caduca)


def contexto_ssl(p12: bytes, clave: str) -> ssl.SSLContext:
    """Contexto TLS con autenticación de cliente. La clave privada solo se escribe
    un instante en un fichero temporal legible únicamente por el proceso."""
    key, cert, extra = _cargar(p12, clave)
    pem = key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()) + cert.public_bytes(Encoding.PEM)
    for c in extra:
        pem += c.public_bytes(Encoding.PEM)
    ctx = ssl.create_default_context()
    fd, ruta = tempfile.mkstemp(suffix=".pem")
    try:
        os.chmod(ruta, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(pem)
        ctx.load_cert_chain(ruta)
    finally:
        os.unlink(ruta)
    return ctx
