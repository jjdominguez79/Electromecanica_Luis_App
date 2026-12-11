"""Validación de NIF españoles: DNI, NIE y NIF de personas jurídicas (CIF)."""

import re

_LETRAS_DNI = "TRWAGMYFPDXBNJZSQVHLCKE"
_LETRAS_CIF_LETRA = "PQRSW"  # control siempre letra (también N; ver abajo)


def normalizar(v: str | None) -> str | None:
    if v is None:
        return None
    v = re.sub(r"[\s\-./]", "", v).upper()
    if v.startswith("ES") and len(v) > 9:
        v = v[2:]
    return v or None


def es_valido(v: str | None) -> bool:
    v = normalizar(v)
    if not v or len(v) != 9:
        return False
    if re.fullmatch(r"\d{8}[A-Z]", v):
        return _LETRAS_DNI[int(v[:8]) % 23] == v[8]
    if re.fullmatch(r"[XYZ]\d{7}[A-Z]", v):
        num = str("XYZ".index(v[0])) + v[1:8]
        return _LETRAS_DNI[int(num) % 23] == v[8]
    if re.fullmatch(r"[KLM]\d{7}[A-Z]", v):  # NIF especiales de personas físicas
        return _LETRAS_DNI[int(v[1:8]) % 23] == v[8]
    if re.fullmatch(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", v):
        digitos = v[1:8]
        pares = sum(int(d) for d in digitos[1::2])
        impares = sum(sum(divmod(int(d) * 2, 10)) for d in digitos[0::2])
        control = (10 - (pares + impares) % 10) % 10
        letra = "JABCDEFGHI"[control]
        if v[0] in _LETRAS_CIF_LETRA or v[0] == "N":
            return v[8] == letra
        if v[0] in "ABEH":
            return v[8] == str(control)
        return v[8] in (str(control), letra)
    return False
