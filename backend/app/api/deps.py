from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import leer_token
from app.db.session import get_db
from app.models import Usuario
from app.models.enums import Rol

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def usuario_actual(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> Usuario:
    no_autorizado = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Sesión no válida o caducada",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = leer_token(token)
        usuario_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise no_autorizado
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not usuario.activo:
        raise no_autorizado
    return usuario


def requiere_rol(*roles: Rol) -> Callable[[Usuario], Usuario]:
    """El gerente siempre tiene acceso."""
    permitidos = {r.value for r in roles} | {Rol.GERENTE.value}

    def _dep(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
        if usuario.rol not in permitidos:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permiso para esta operación")
        return usuario

    return _dep


# Atajos habituales
oficina = requiere_rol(Rol.RECEPCION)
taller = requiere_rol(Rol.RECEPCION, Rol.JEFE_TALLER)
solo_gerente = requiere_rol()
