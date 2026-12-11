"""Contraseñas (scrypt de la librería estándar) y tokens JWT."""

import base64
import hashlib
import hmac
import os
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import settings

_ALGORITMO = "HS256"
_N, _R, _P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return "scrypt${}${}".format(
        base64.b64encode(salt).decode(), base64.b64encode(digest).decode()
    )


def verify_password(password: str, almacenado: str) -> bool:
    try:
        _, salt_b64, digest_b64 = almacenado.split("$")
    except ValueError:
        return False
    salt = base64.b64decode(salt_b64)
    esperado = base64.b64decode(digest_b64)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return hmac.compare_digest(digest, esperado)


def crear_token(usuario_id: int, rol: str) -> str:
    ahora = datetime.now(UTC)
    payload = {
        "sub": str(usuario_id),
        "rol": rol,
        "iat": ahora,
        "exp": ahora + timedelta(minutes=settings.token_minutos),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=_ALGORITMO)


def leer_token(token: str) -> dict:
    return jwt.decode(token, settings.secret_key, algorithms=[_ALGORITMO])
